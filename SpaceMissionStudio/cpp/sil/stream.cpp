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

#include "stream.hpp"

#include <algorithm>
#include <chrono>
#include <utility>

#ifdef _WIN32
#include <winsock2.h>
#include <condition_variable>
#include <mutex>
#include <thread>
#else
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

namespace sms::sil {
namespace {

using Clock = std::chrono::steady_clock;
using std::chrono::nanoseconds;

constexpr std::size_t kBlock = 65536;
constexpr const char* kEnded = "the flight software closed the link";
constexpr const char* kReading = "the link to the flight software failed";
constexpr const char* kSending = "the link to the flight software failed while sending";

/// When a wait ends that starts now.
class Deadline {
  public:
    explicit Deadline(double limit_s) : limit_s_(limit_s) { restart(); }
    void restart() { end_ = Clock::now() + nanoseconds(static_cast<std::int64_t>(std::max(limit_s_, 0.0) * 1e9)); }
    bool over() const { return limit_s_ >= 0.0 && Clock::now() >= end_; }
    /// What is left; at most a day, also without a limit.
    nanoseconds left() const
    {
        const nanoseconds most = std::chrono::hours(24);
        return limit_s_ < 0.0 ? most : std::clamp<nanoseconds>(end_ - Clock::now(), nanoseconds(0), most);
    }

  private:
    double limit_s_;
    Clock::time_point end_;
};

#ifdef _WIN32

using Handle = SOCKET;
bool would_wait(int error) { return error == WSAEWOULDBLOCK || error == WSAEINTR; }
int last_error() { return ::WSAGetLastError(); }
std::string text_of(int error) { return "error " + std::to_string(error); }
void close_handle(Handle s) { ::closesocket(s); }
void do_not_block(Handle s)
{
    u_long on = 1;
    ::ioctlsocket(s, FIONBIO, &on);
}
std::ptrdiff_t read_from(Handle s, std::uint8_t* data, std::size_t octets)
{
    return ::recv(s, reinterpret_cast<char*>(data), static_cast<int>(octets), 0);
}
std::ptrdiff_t write_to(Handle s, bool, const std::uint8_t* data, std::size_t octets)
{
    // Windows takes the whole of one call into its memory, however long it is, also when the other side reads nothing.
    // In parts, the send ends at its limit as on Linux.
    constexpr std::size_t kPart = 1U << 18;
    return ::send(s, reinterpret_cast<const char*>(data), static_cast<int>(std::min(octets, kPart)), 0);
}
void poll_for(pollfd* what, unsigned count, nanoseconds left)
{
    const auto ms = std::chrono::ceil<std::chrono::milliseconds>(left).count();
    ::WSAPoll(what, count, static_cast<int>(ms));
}

#else

using Handle = int;
bool would_wait(int error) { return error == EAGAIN || error == EWOULDBLOCK || error == EINTR; }
int last_error() { return errno; }
std::string text_of(int error) { return std::strerror(error); }
void close_handle(Handle s) { ::close(s); }
void do_not_block(Handle s) { ::fcntl(s, F_SETFL, ::fcntl(s, F_GETFL) | O_NONBLOCK); }
std::ptrdiff_t read_from(Handle s, std::uint8_t* data, std::size_t octets) { return ::read(s, data, octets); }
std::ptrdiff_t write_to(Handle s, bool is_socket, const std::uint8_t* data, std::size_t octets)
{
    // A pipe without a reader gives a signal, which Python ignores for the whole process.
    return is_socket ? ::send(s, data, octets, MSG_NOSIGNAL) : ::write(s, data, octets);
}
void poll_for(pollfd* what, unsigned count, nanoseconds left)
{
    const timespec limit{static_cast<time_t>(left.count() / 1'000'000'000), static_cast<long>(left.count() % 1'000'000'000)};
    ::ppoll(what, count, &limit, nullptr);
}

#endif

/// A handle to read from and one to write to that both can say "wait": a
/// socket is both at once. Pipes are like this on Linux only.
class PolledStream : public Stream {
  public:
    PolledStream(Handle from, Handle to, AroundWait around_wait) : Stream(std::move(around_wait)), from_(from), to_(to)
    {
        do_not_block(from_);
        do_not_block(to_);
    }
    ~PolledStream() override
    {
        close_handle(from_);
        if (to_ != from_) {
            close_handle(to_);
        }
    }

    Result send(const Bytes& data, double limit_s) override
    {
        Deadline deadline(limit_s);
        for (std::size_t done = 0; done < data.size();) {
            const std::ptrdiff_t taken = write_to(to_, to_ == from_, data.data() + done, data.size() - done);
            if (taken < 0) {
                if (const int error = last_error(); !would_wait(error)) {
                    return closed(kSending, text_of(error));
                }
            }
            done += static_cast<std::size_t>(std::max<std::ptrdiff_t>(taken, 0));
            if (done == data.size()) {
                break;
            }
            const bool heard = !ended_ && read_some();
            if (error_ != 0) {
                return closed(kSending, text_of(error_));
            }
            if (taken > 0 || heard) {
                deadline.restart();
                continue;
            }
            // Only now, after the try: a stall of this process is not the silence of the program.
            if (deadline.over()) {
                return Result::TimedOut;
            }
            wait(true, deadline);
        }
        return Result::Done;
    }

    Result wait_for(std::size_t octets, double limit_s) override
    {
        const Deadline deadline(limit_s);
        while (size() < octets) {
            if (ended_) {
                return closed(kEnded);
            }
            if (read_some()) {
                continue;
            }
            if (error_ != 0) {
                return closed(kReading, text_of(error_));
            }
            if (ended_) {
                continue;
            }
            if (deadline.over()) {
                return Result::TimedOut;
            }
            wait(false, deadline);
        }
        return Result::Done;
    }

  private:
    /// Keeps what has arrived, without waiting; whether there was anything.
    bool read_some()
    {
        block_.resize(kBlock);
        const std::ptrdiff_t got = read_from(from_, block_.data(), block_.size());
        if (got > 0) {
            keep(block_.data(), static_cast<std::size_t>(got));
            return true;
        }
        if (got == 0) {
            ended_ = true;
        } else if (const int error = last_error(); !would_wait(error)) {
            error_ = error;
        }
        return false;
    }

    void wait(bool to_send, const Deadline& deadline)
    {
        pollfd what[2]{};
        unsigned count = 0;
        if (!ended_) {
            what[count].fd = from_;
            what[count++].events = POLLIN;
        }
        if (to_send) {
            what[count].fd = to_;
            what[count++].events = POLLOUT;
        }
        around_wait_([&] { poll_for(what, count, deadline.left()); });
    }

    Handle from_, to_;
    Bytes block_;
    bool ended_ = false;
    int error_ = 0;
};

#ifdef _WIN32

/// Windows cannot wait for a pipe with a time limit, so a thread reads and one
/// writes. Each has its own handle, and closes it when it ends. They can be in
/// a call that ends only with the program: nothing waits for them.
class PipeStream : public Stream {
  public:
    PipeStream(HANDLE from, HANDLE to, AroundWait around_wait) : Stream(std::move(around_wait)), shared_(std::make_shared<Shared>())
    {
        std::thread([shared = shared_, from] { read_all(*shared, from); }).detach();
        std::thread([shared = shared_, to] { write_all(*shared, to); }).detach();
    }
    ~PipeStream() override
    {
        const std::scoped_lock lock(shared_->guard);
        shared_->over = true;
        shared_->changed.notify_all();
    }

    Result send(const Bytes& data, double limit_s) override
    {
        Deadline deadline(limit_s);
        std::unique_lock lock(shared_->guard);
        if (shared_->write_error == 0 && !data.empty()) {
            shared_->out = data;
            shared_->written = 0;
            shared_->changed.notify_all();
            auto seen = progress();
            while (!shared_->out.empty() && shared_->write_error == 0) {
                if (deadline.over()) {
                    return Result::TimedOut;
                }
                around_wait_([&] { shared_->changed.wait_for(lock, deadline.left()); });
                if (progress() != seen) {
                    seen = progress();
                    deadline.restart();
                }
            }
        }
        return shared_->write_error == 0 ? Result::Done
                                         : closed(kSending, "error " + std::to_string(shared_->write_error));
    }

    Result wait_for(std::size_t octets, double limit_s) override
    {
        const Deadline deadline(limit_s);
        std::unique_lock lock(shared_->guard);
        while (true) {
            keep(shared_->arrived.data(), shared_->arrived.size());
            shared_->arrived.clear();
            if (size() >= octets) {
                return Result::Done;
            }
            if (shared_->ended) {
                return closed(kEnded);
            }
            if (deadline.over()) {
                return Result::TimedOut;
            }
            around_wait_([&] { shared_->changed.wait_for(lock, deadline.left()); });
        }
    }

  private:
    struct Shared {
        std::mutex guard;
        std::condition_variable changed;
        Bytes arrived, out;
        std::size_t written = 0;
        std::uint64_t heard = 0;
        unsigned long write_error = 0;
        bool ended = false, over = false;
    };

    std::pair<std::size_t, std::uint64_t> progress() const { return {shared_->written, shared_->heard}; }

    static void read_all(Shared& shared, HANDLE from)
    {
        Bytes block(kBlock);
        for (bool more = true; more;) {
            DWORD got = 0;
            more = ::ReadFile(from, block.data(), static_cast<DWORD>(block.size()), &got, nullptr) != 0 && got > 0;
            const std::scoped_lock lock(shared.guard);
            shared.arrived.insert(shared.arrived.end(), block.begin(), block.begin() + static_cast<std::ptrdiff_t>(got));
            ++shared.heard;
            shared.ended = !more;
            shared.changed.notify_all();
        }
        ::CloseHandle(from);
    }

    static void write_all(Shared& shared, HANDLE to)
    {
        std::unique_lock lock(shared.guard);
        while (true) {
            shared.changed.wait(lock, [&] { return shared.over || !shared.out.empty(); });
            if (shared.over) {
                break;
            }
            const Bytes part(shared.out.begin() + static_cast<std::ptrdiff_t>(shared.written),
                             shared.out.begin() + static_cast<std::ptrdiff_t>(std::min(shared.out.size(), shared.written + kBlock)));
            lock.unlock();
            DWORD done = 0;
            const bool good = ::WriteFile(to, part.data(), static_cast<DWORD>(part.size()), &done, nullptr) != 0;
            const DWORD error = good ? 0 : ::GetLastError();
            lock.lock();
            shared.written += done;
            if (!good) {
                shared.write_error = error;
            }
            if (!good || shared.written >= shared.out.size()) {
                shared.out.clear();
            }
            shared.changed.notify_all();
            if (!good) {
                break;
            }
        }
        lock.unlock();
        ::CloseHandle(to);  // the program sees the end after the last frame
    }

    std::shared_ptr<Shared> shared_;
};

#endif

}  // namespace

std::unique_ptr<Stream> Stream::socket(std::intptr_t handle, AroundWait around_wait)
{
    const auto s = static_cast<Handle>(handle);
    return std::make_unique<PolledStream>(s, s, std::move(around_wait));
}

std::unique_ptr<Stream> Stream::pipes(std::intptr_t from, std::intptr_t to, AroundWait around_wait)
{
#ifdef _WIN32
    return std::make_unique<PipeStream>(reinterpret_cast<HANDLE>(from), reinterpret_cast<HANDLE>(to), std::move(around_wait));
#else
    return std::make_unique<PolledStream>(static_cast<Handle>(from), static_cast<Handle>(to), std::move(around_wait));
#endif
}

void Stream::drop(std::size_t octets)
{
    first_ += std::min(octets, size());
    if (first_ == arrived_.size()) {
        arrived_.clear();
        first_ = 0;
    } else if (first_ > kBlock) {
        arrived_.erase(arrived_.begin(), arrived_.begin() + static_cast<std::ptrdiff_t>(first_));
        first_ = 0;
    }
}

Stream::Result Stream::closed(const char* what, const std::string& why)
{
    problem_ = what;
    if (!why.empty()) {
        problem_.append(" (").append(why).append(")");
    }
    return Result::Closed;
}

}  // namespace sms::sil
