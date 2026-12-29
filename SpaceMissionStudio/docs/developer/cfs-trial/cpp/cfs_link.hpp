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

// The sockets of the trial's cFS link (Linux): datagrams out in the step, datagrams
// in on a thread of its own, each with the monotonic time of its arrival.
// 127.0.0.1 only: the address is not an input.
#pragma once

#include "cfs_message.hpp"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <thread>
#include <utility>

namespace sms::cfs {

inline std::int64_t monotonic_ns()
{
    return std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

struct Arrival {
    std::int64_t at_ns = 0;
    Bytes message;
};

class Link {
  public:
    /// `copy_port`: a second program on this computer gets a copy of each message in and out; 0: none.
    Link(int command_port, int telemetry_port, int copy_port = 0) : command_port_(command_port), copy_port_(copy_port)
    {
        out_ = open();
        in_ = open();
        const int octets = 4 << 20;
        ::setsockopt(in_, SOL_SOCKET, SO_RCVBUF, &octets, sizeof octets);
        const sockaddr_in here = local(telemetry_port);
        if (::bind(in_, reinterpret_cast<const sockaddr*>(&here), sizeof here) != 0) {
            const std::string why = std::strerror(errno);
            ::close(out_);
            ::close(in_);
            throw std::runtime_error("cannot use the port " + std::to_string(telemetry_port) + " for the telemetry of cFS: " + why);
        }
        thread_ = std::thread([this] { receive(); });
    }

    ~Link()
    {
        stop_ = true;
        thread_.join();
        ::close(out_);
        ::close(in_);
    }

    Link(const Link&) = delete;
    Link& operator=(const Link&) = delete;

    /// False when the computer did not take it. It never waits.
    bool send(const Bytes& message)
    {
        if (copy_port_ != 0) {
            to(copy_port_, message);
        }
        return to(command_port_, message);
    }

    std::deque<Arrival> take()
    {
        std::lock_guard lock(mutex_);
        return std::exchange(arrived_, {});
    }

    /// The next message with this ID, or none at the deadline; what arrives before it stays for take().
    std::optional<Arrival> wait_for(std::uint16_t id, std::int64_t deadline_ns)
    {
        const std::chrono::steady_clock::time_point until{std::chrono::nanoseconds(deadline_ns)};
        std::unique_lock lock(mutex_);
        for (;;) {
            for (auto one = arrived_.begin(); one != arrived_.end(); ++one) {
                if (id_of(one->message) == id) {
                    Arrival found = std::move(*one);
                    arrived_.erase(one);
                    return found;
                }
            }
            if (changed_.wait_until(lock, until) == std::cv_status::timeout) {
                return std::nullopt;
            }
        }
    }

    std::int64_t last_arrival_ns() const { return last_arrival_ns_; }
    std::uint64_t wrong_layout() const { return wrong_layout_; }
    std::string last_problem()
    {
        std::lock_guard lock(mutex_);
        return last_problem_;
    }

  private:
    static int open()
    {
        const int found = ::socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
        if (found < 0) {
            throw std::runtime_error(std::string("cannot open a socket: ") + std::strerror(errno));
        }
        return found;
    }

    static sockaddr_in local(int port)
    {
        sockaddr_in address{};
        address.sin_family = AF_INET;
        address.sin_port = htons(static_cast<std::uint16_t>(port));
        address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        return address;
    }

    bool to(int port, const Bytes& message) const
    {
        const sockaddr_in there = local(port);
        return ::sendto(out_, message.data(), message.size(), MSG_DONTWAIT, reinterpret_cast<const sockaddr*>(&there),
                        sizeof there) == static_cast<ssize_t>(message.size());
    }

    void receive()
    {
        Bytes buffer(65536);
        pollfd wait{in_, POLLIN, 0};
        while (!stop_) {
            if (::poll(&wait, 1, 100) <= 0) {
                continue;
            }
            const ssize_t size = ::recv(in_, buffer.data(), buffer.size(), 0);
            const std::int64_t now = monotonic_ns();
            if (size < 0) {
                continue;
            }
            Bytes message(buffer.begin(), buffer.begin() + size);
            if (copy_port_ != 0) {
                to(copy_port_, message);
            }
            const std::string wrong = problem(message);
            {
                std::lock_guard lock(mutex_);
                last_arrival_ns_ = now;
                if (wrong.empty()) {
                    arrived_.push_back({now, std::move(message)});
                } else {
                    ++wrong_layout_;
                    last_problem_ = wrong;
                }
            }
            changed_.notify_all();
        }
    }

    const int command_port_, copy_port_;
    int out_ = -1, in_ = -1;
    std::mutex mutex_;
    std::condition_variable changed_;
    std::deque<Arrival> arrived_;
    std::string last_problem_;
    std::atomic<std::int64_t> last_arrival_ns_{0};
    std::atomic<std::uint64_t> wrong_layout_{0};
    std::atomic<bool> stop_{false};
    std::thread thread_;
};

}  // namespace sms::cfs
