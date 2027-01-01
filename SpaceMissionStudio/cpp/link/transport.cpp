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

#include "transport.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <stdexcept>
#include <utility>

#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#else
#include <cerrno>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

namespace sms::link {
namespace {

using Clock = std::chrono::steady_clock;
using std::chrono::milliseconds;

constexpr int kLook = 50;                      // [ms] the thread looks this often whether the run has ended
constexpr auto kFarewell = milliseconds(2000);  // for the ground tool to read the last packets and close
constexpr std::size_t kMostWaiting = 4096;      // packets; more stay in the socket, which holds the sender back
constexpr int kReceiveOctets = 4 << 20;         // for the datagrams that come while the thread does not run
constexpr std::size_t kLengthField = 4, kPrimaryHeader = 6;

#ifdef _WIN32
using Handle = SOCKET;
using Length = int;
int last_error() { return ::WSAGetLastError(); }
bool would_wait(int error) { return error == WSAEWOULDBLOCK || error == WSAEINTR; }
bool in_use(int error) { return error == WSAEADDRINUSE; }
bool refused(int error) { return error == WSAEACCES; }
constexpr const char* kRefused = "Windows keeps it for itself, or a program of another user has it";
void close_socket(Handle s) { ::closesocket(s); }
void do_not_block(Handle s)
{
    u_long on = 1;
    ::ioctlsocket(s, FIONBIO, &on);
}
int wait_on(pollfd& what, int limit_ms) { return ::WSAPoll(&what, 1, limit_ms); }
constexpr int kSendFlags = 0, kEnd = SD_SEND, kBoth = SD_BOTH;
/// Winsock, from the first link of the process until its end.
struct Library {
    Library()
    {
        WSADATA data;
        if (::WSAStartup(MAKEWORD(2, 2), &data) != 0) {
            throw std::runtime_error("link: Windows gives no sockets");
        }
    }
};
void sockets_ready() { static const Library library; }
#else
using Handle = int;
using Length = std::size_t;
int last_error() { return errno; }
bool would_wait(int error) { return error == EAGAIN || error == EWOULDBLOCK || error == EINTR; }
bool in_use(int error) { return error == EADDRINUSE; }
bool refused(int error) { return error == EACCES; }
constexpr const char* kRefused = "a port below 1024 is for an administrator";
void close_socket(Handle s) { ::close(s); }
void do_not_block(Handle s) { ::fcntl(s, F_SETFL, ::fcntl(s, F_GETFL) | O_NONBLOCK); }
int wait_on(pollfd& what, int limit_ms) { return ::poll(&what, 1, limit_ms); }
constexpr int kSendFlags = MSG_NOSIGNAL, kEnd = SHUT_WR, kBoth = SHUT_RDWR;
void sockets_ready() {}
#endif

/// This computer only (decision TLM-2).
sockaddr_in local_address(int port)
{
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_port = htons(static_cast<std::uint16_t>(port));
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    return address;
}

bool ready(Handle s, short events, int limit_ms)
{
    pollfd what{};
    what.fd = s;
    what.events = events;
    return wait_on(what, limit_ms) > 0;
}

}  // namespace

std::int64_t monotonic_ns()
{
    return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch()).count();
}

Transport::Transport(const TransportSettings& settings) : settings_(settings)
{
    sockets_ready();
    if (settings_.tcp) {
        listener_ = open(true, settings_.port);
    } else {
        if (settings_.command_port > 0) {
            receiver_ = open(false, settings_.command_port);
            ::setsockopt(static_cast<Handle>(receiver_), SOL_SOCKET, SO_RCVBUF, reinterpret_cast<const char*>(&kReceiveOctets),
                         sizeof kReceiveOctets);
        }
        sender_ = static_cast<Socket>(::socket(AF_INET, SOCK_DGRAM, 0));
        do_not_block(static_cast<Handle>(sender_));
    }
    if (settings_.tcp || receiver_ != kNone) {
        thread_ = std::thread([this] { receive(); });
    }
}

Transport::~Transport()
{
    if (connected_) {
        finishing_ = true;
        {
            const std::scoped_lock lock(sending_);
            if (connection_ != kNone) {
                ::shutdown(static_cast<Handle>(connection_), kEnd);
            }
        }
        std::unique_lock lock(arriving_);
        settings_.around_wait([&] { changed_.wait_for(lock, kFarewell, [this] { return !connected_; }); });
    }
    stop_ = true;
    if (thread_.joinable()) {
        thread_.join();
    }
    for (const Socket s : {listener_, sender_, receiver_, connection_}) {
        if (s != kNone) {
            close_socket(static_cast<Handle>(s));
        }
    }
}

Transport::Socket Transport::open(bool stream, int port) const
{
    const Handle s = ::socket(AF_INET, stream ? SOCK_STREAM : SOCK_DGRAM, 0);
    const int on = 1;
#ifdef _WIN32
    // Without it another program could take the port at the same time.
    ::setsockopt(s, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, reinterpret_cast<const char*>(&on), sizeof on);
#else
    if (stream) {  // a run that starts right after another one gets the same port
        ::setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &on, sizeof on);
    }
#endif
    const sockaddr_in address = local_address(port);
    if (::bind(s, reinterpret_cast<const sockaddr*>(&address), sizeof address) != 0 || (stream && ::listen(s, 1) != 0)) {
        const int error = last_error();
        close_socket(s);
        const char* kind = stream ? "TCP" : "UDP";
        std::array<char, 200> text{};  // std::string's own + would need the libstdc++ of GCC 13
        if (in_use(error)) {
            std::snprintf(text.data(), text.size(), "%s: the %s port %d is in use by another program", settings_.name, kind, port);
        } else if (refused(error)) {
            std::snprintf(text.data(), text.size(), "%s: the system refuses the %s port %d: %s. Choose another port",
                          settings_.name, kind, port, kRefused);
        } else {
            std::snprintf(text.data(), text.size(), "%s: the %s port %d cannot be opened (error %d)", settings_.name, kind,
                          port, error);
        }
        throw std::runtime_error(text.data());
    }
    do_not_block(s);
    return static_cast<Socket>(s);
}

bool Transport::wait_for_ground_tool(double limit_s)
{
    std::unique_lock lock(arriving_);
    settings_.around_wait(
        [&] { changed_.wait_for(lock, std::chrono::duration<double>(limit_s), [this] { return connected(); }); });
    return connected();
}

std::size_t Transport::send(const Bytes& data, const std::vector<std::size_t>& ends)
{
    if (settings_.tcp) {
        return send_stream(data, ends);
    }
    std::size_t sent = 0, start = 0;
    for (const std::size_t end : ends) {
        if (settings_.copy_port > 0) {
            datagram(settings_.copy_port, data.data() + start, end - start);
        }
        if (datagram(settings_.port, data.data() + start, end - start)) {
            ++sent;
        }
        start = end;
    }
    return sent;
}

/// Whether the computer took it; nobody can know whether a program did.
bool Transport::datagram(int port, const std::uint8_t* data, std::size_t octets) const
{
    const sockaddr_in to = local_address(port);
    const auto done = ::sendto(static_cast<Handle>(sender_), reinterpret_cast<const char*>(data), static_cast<Length>(octets), 0,
                               reinterpret_cast<const sockaddr*>(&to), sizeof to);
    return done >= 0 && static_cast<std::size_t>(done) == octets;
}

std::size_t Transport::send_stream(const Bytes& data, const std::vector<std::size_t>& ends)
{
    const std::scoped_lock lock(sending_);
    if (!connected_) {
        return 0;
    }
    const auto s = static_cast<Handle>(connection_);
    const auto limit = Clock::now() + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(settings_.send_limit_s));
    std::size_t done = 0;
    while (done < data.size()) {
        const auto n = ::send(s, reinterpret_cast<const char*>(data.data() + done), static_cast<Length>(data.size() - done), kSendFlags);
        if (n > 0) {
            done += static_cast<std::size_t>(n);
            continue;
        }
        const bool waits = n < 0 && would_wait(last_error());
        const auto left = std::chrono::duration_cast<milliseconds>(limit - Clock::now()).count();
        if (waits && left > 0) {
            settings_.around_wait([&] { ready(s, POLLOUT, static_cast<int>(std::min<long long>(left, kLook))); });
            continue;
        }
        if (waits) {
            ++closed_slow_;
        }
        ::shutdown(s, kBoth);  // the thread then ends the connection
        break;
    }
    return static_cast<std::size_t>(std::upper_bound(ends.begin(), ends.end(), done) - ends.begin());
}

std::deque<Arrival> Transport::take()
{
    const std::scoped_lock lock(arriving_);
    return std::exchange(arrived_, {});
}

bool Transport::wait_for_packet(std::int64_t deadline_ns)
{
    const Clock::time_point until{std::chrono::duration_cast<Clock::duration>(std::chrono::nanoseconds(deadline_ns))};
    std::unique_lock lock(arriving_);
    if (arrived_.empty()) {
        settings_.around_wait([&] { changed_.wait_until(lock, until, [this] { return !arrived_.empty(); }); });
    }
    return !arrived_.empty();
}

void Transport::receive()
{
    Bytes stream, block(65536);
    while (!stop_) {
        if (settings_.tcp && !connected_) {
            stream.clear();
            if (finishing_) {
                return;
            }
            accept_one();
            continue;
        }
        const auto s = static_cast<Handle>(settings_.tcp ? connection_ : receiver_);
        if (full()) {
            std::this_thread::sleep_for(milliseconds(1));
            continue;
        }
        if (!ready(s, POLLIN, kLook)) {
            continue;
        }
        const auto n = ::recv(s, reinterpret_cast<char*>(block.data()), static_cast<Length>(block.size()), 0);
        if (n > 0 && !settings_.tcp) {
            const std::int64_t now = monotonic_ns();
            if (settings_.copy_port > 0) {
                datagram(settings_.copy_port, block.data(), static_cast<std::size_t>(n));
            }
            store(Bytes(block.begin(), block.begin() + n), now);
        } else if (n > 0) {
            stream.insert(stream.end(), block.begin(), block.begin() + n);
            if (!cut_packets(stream)) {
                ++closed_invalid_;
                end_connection();
            }
        } else if (settings_.tcp && (n == 0 || !would_wait(last_error()))) {
            end_connection();
        }  // UDP: Windows reports here that nobody took a packet of ours, which is no error of the run
    }
}

void Transport::accept_one()
{
    const auto listener = static_cast<Handle>(listener_);
    if (!ready(listener, POLLIN, kLook)) {
        return;
    }
    const Handle s = ::accept(listener, nullptr, nullptr);
    if (static_cast<Socket>(s) == kNone) {
        return;
    }
    const int on = 1;
    ::setsockopt(s, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&on), sizeof on);
    do_not_block(s);
    {
        const std::scoped_lock lock(sending_, arriving_);
        connection_ = static_cast<Socket>(s);
        connected_ = true;
    }
    changed_.notify_all();
}

void Transport::end_connection()
{
    {
        const std::scoped_lock lock(sending_, arriving_);
        close_socket(static_cast<Handle>(connection_));
        connection_ = kNone;
        connected_ = false;
    }
    changed_.notify_all();
}

/// Takes each whole packet from the front of `stream`. False when the bytes are no space packet of version 0: the
/// start of the next one cannot be found then.
bool Transport::cut_packets(Bytes& stream)
{
    std::size_t at = 0;
    while (stream.size() - at >= kPrimaryHeader) {
        if (stream[at] >> 5 != 0) {
            return false;
        }
        const std::size_t octets = kPrimaryHeader + 1 +
            (static_cast<std::size_t>(stream[at + kLengthField]) << 8 | stream[at + kLengthField + 1]);
        if (stream.size() - at < octets) {
            break;
        }
        store(Bytes(stream.begin() + static_cast<std::ptrdiff_t>(at), stream.begin() + static_cast<std::ptrdiff_t>(at + octets)),
              monotonic_ns());
        at += octets;
    }
    stream.erase(stream.begin(), stream.begin() + static_cast<std::ptrdiff_t>(at));
    return true;
}

void Transport::store(Bytes packet, std::int64_t at_ns)
{
    {
        const std::scoped_lock lock(arriving_);
        arrived_.push_back({std::move(packet), at_ns});
    }
    changed_.notify_all();
}

bool Transport::full()
{
    const std::scoped_lock lock(arriving_);
    return arrived_.size() >= kMostWaiting;
}

}  // namespace sms::link
