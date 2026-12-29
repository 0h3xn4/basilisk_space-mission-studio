//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//

// The sockets of the ground link: UDP both ways, or one TCP connection
// that carries both. Linux only in the trial (Windows needs Winsock).
#pragma once

#include <arpa/inet.h>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <deque>
#include <mutex>
#include <netinet/tcp.h>
#include <poll.h>
#include <stdexcept>
#include <string>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace sms::link {

using Bytes = std::vector<std::uint8_t>;

/// This computer only (decision TLM-2). The address is not an input.
inline sockaddr_in local_address(int port)
{
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_port = htons(static_cast<std::uint16_t>(port));
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    return address;
}

/// Sends the packets of a step and collects what arrives. `send` runs in
/// the step; a thread of its own receives.
class Transport {
  public:
    Transport(bool tcp, int port, int command_port) : tcp_(tcp), to_(local_address(port))
    {
        if (tcp_) {
            listener_ = open(SOCK_STREAM, port);
            if (::listen(listener_, 1) != 0) {
                fail("cannot listen on the port", port);
            }
        } else {
            sender_ = ::socket(AF_INET, SOCK_DGRAM, 0);
            if (command_port > 0) {
                receiver_ = open(SOCK_DGRAM, command_port);
            }
        }
        if (tcp_ || receiver_ >= 0) {
            thread_ = std::thread([this] { receive(); });
        }
    }

    Transport(const Transport&) = delete;
    Transport& operator=(const Transport&) = delete;

    ~Transport()
    {
        stop_ = true;
        if (thread_.joinable()) {
            thread_.join();
        }
        for (int s : {listener_, sender_, receiver_, connection_.load()}) {
            if (s >= 0) {
                ::close(s);
            }
        }
    }

    /// Before the run: waits until a ground tool has connected (TCP).
    bool wait_for_ground_tool(double timeout_s)
    {
        std::unique_lock lock(mutex_);
        return changed_.wait_for(lock, std::chrono::duration<double>(timeout_s), [this] { return connection_ >= 0; });
    }

    /// The packets of a step, one after the other in `data`; `ends` has the
    /// end of each. Returns how many went out. TCP waits while the ground
    /// tool is slower than the run, so it loses none. When a step's packets
    /// do not go out in 5 s, the connection counts as broken and the run
    /// goes on.
    std::size_t send(const Bytes& data, const std::vector<std::size_t>& ends)
    {
        if (tcp_) {
            return send_stream(data, ends);
        }
        std::size_t sent = 0, start = 0;
        for (std::size_t end : ends) {
            const auto wanted = static_cast<ssize_t>(end - start);
            if (::sendto(sender_, data.data() + start, end - start, 0, reinterpret_cast<sockaddr*>(&to_), sizeof to_) ==
                wanted) {
                ++sent;
            }
            start = end;
        }
        return sent;
    }

    /// The packets that have arrived since the last call, in their order.
    std::deque<Bytes> take()
    {
        const std::scoped_lock lock(mutex_);
        return std::exchange(arrived_, {});
    }

  private:
    [[noreturn]] static void fail(const char* what, int port)
    {
        throw std::runtime_error(std::string("ground link: ") + what + " " + std::to_string(port) + ": " +
                                 std::strerror(errno));
    }

    static int open(int type, int port)
    {
        const int s = ::socket(AF_INET, type, 0);
        const int on = 1;
        if (type == SOCK_STREAM) {
            ::setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &on, sizeof on);
        }
        const sockaddr_in address = local_address(port);
        if (::bind(s, reinterpret_cast<const sockaddr*>(&address), sizeof address) != 0) {
            ::close(s);
            fail("cannot use the port", port);
        }
        return s;
    }

    std::size_t send_stream(const Bytes& data, const std::vector<std::size_t>& ends)
    {
        const int s = connection_;
        if (s < 0) {
            return 0;
        }
        const ssize_t n = ::send(s, data.data(), data.size(), MSG_NOSIGNAL);
        const std::size_t done = n > 0 ? static_cast<std::size_t>(n) : 0;
        if (done < data.size()) {  // the 5 s of the socket are over, or the other side has gone
            int expected = s;
            connection_.compare_exchange_strong(expected, -1);
        }
        std::size_t sent = 0;
        while (sent < ends.size() && ends[sent] <= done) {
            ++sent;
        }
        return sent;
    }

    void receive()
    {
        Bytes stream, block(65536);
        int reading = receiver_;
        while (!stop_) {
            if (tcp_ && connection_ < 0) {
                if (reading >= 0) {
                    ::close(reading);
                    reading = -1;
                }
                accept_one();
                reading = connection_;
                stream.clear();
                continue;
            }
            pollfd wait{reading, POLLIN, 0};
            if (::poll(&wait, 1, 50) <= 0) {
                continue;
            }
            const ssize_t n = ::recv(reading, block.data(), block.size(), 0);
            if (!tcp_) {
                if (n > 0) {
                    store(Bytes(block.begin(), block.begin() + n));
                }
                continue;
            }
            if (n <= 0) {
                connection_ = -1;
                continue;
            }
            stream.insert(stream.end(), block.begin(), block.begin() + n);
            while (stream.size() >= 7) {  // the length field cuts the stream into packets
                const std::size_t octets = 7u + (static_cast<std::size_t>(stream[4]) << 8 | stream[5]);
                if (stream.size() < octets) {
                    break;
                }
                const auto end = stream.begin() + static_cast<std::ptrdiff_t>(octets);
                store(Bytes(stream.begin(), end));
                stream.erase(stream.begin(), end);
            }
        }
    }

    void accept_one()
    {
        pollfd wait{listener_, POLLIN, 0};
        if (::poll(&wait, 1, 50) <= 0) {
            return;
        }
        const int s = ::accept(listener_, nullptr, nullptr);
        if (s < 0) {
            return;
        }
        const int on = 1;
        const timeval limit{5, 0};
        ::setsockopt(s, IPPROTO_TCP, TCP_NODELAY, &on, sizeof on);
        ::setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &limit, sizeof limit);
        {
            const std::scoped_lock lock(mutex_);
            connection_ = s;
        }
        changed_.notify_all();
    }

    void store(Bytes packet)
    {
        const std::scoped_lock lock(mutex_);
        arrived_.push_back(std::move(packet));
    }

    bool tcp_;
    sockaddr_in to_;
    int listener_ = -1, sender_ = -1, receiver_ = -1;
    std::atomic<int> connection_{-1};
    std::atomic<bool> stop_{false};
    std::mutex mutex_;
    std::condition_variable changed_;
    std::deque<Bytes> arrived_;
    std::thread thread_;
};

}  // namespace sms::link
