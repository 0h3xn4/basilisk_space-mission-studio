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

// The sockets of a link: packets out in the step, packets in on a thread of
// its own. It knows neither Basilisk nor what a packet holds, only its length.
#pragma once

#include <atomic>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace sms::link {

using Bytes = std::vector<std::uint8_t>;

/// [ns] on the monotonic clock, which no correction of the computer's time moves.
std::int64_t monotonic_ns();

/// A packet and the moment at which the computer gave it to the program.
struct Arrival {
    Bytes data;
    std::int64_t at_ns = 0;  ///< [ns] monotonic
};

struct TransportSettings {
    bool tcp = true;
    int port = 0;            ///< TCP: the run listens on it. UDP: the packets go to it
    int command_port = 0;    ///< UDP only: where commands arrive; 0: none
    int copy_port = 0;       ///< UDP only: another program gets a copy of each packet, out and in; 0: none
    const char* name = "ground link";  ///< for a person, in front of an error
    double send_limit_s = 5; ///< [s] TCP: a step that waits longer for the ground tool closes the connection
    /// Calls the wait that it gets. A program with a lock that its other threads need frees it here meanwhile.
    std::function<void(const std::function<void()>&)> around_wait = [](const std::function<void()>& wait) { wait(); };
};

/// Sockets on 127.0.0.1 only: the address is not an input (decision TLM-2).
/// Over TCP the run is the server, for one ground tool at a time; a ground
/// tool that has gone can connect again.
class Transport {
  public:
    /// Throws std::runtime_error when a port cannot be used.
    explicit Transport(const TransportSettings& settings);
    /// Closes the connection after what was sent has gone out.
    ~Transport();
    Transport(const Transport&) = delete;
    Transport& operator=(const Transport&) = delete;

    /// TCP: waits until a ground tool is connected. UDP: true at once.
    bool wait_for_ground_tool(double limit_s);
    bool connected() const { return !settings_.tcp || connected_; }

    /// The packets of a step, one after the other in `data`; `ends` has the
    /// end of each. Returns how many went out whole. Over TCP it waits while
    /// the ground tool is slower than the run, so none is lost, up to the limit.
    std::size_t send(const Bytes& data, const std::vector<std::size_t>& ends);

    /// The packets that have arrived since the last call, in their order.
    std::deque<Arrival> take();

    /// Waits until a packet is there for take(), at most until `deadline_ns` on the monotonic clock.
    /// Returns whether there is one.
    bool wait_for_packet(std::int64_t deadline_ns);

    /// Connections that ended because the ground tool was too slow, or sent bytes that are no packet.
    std::uint64_t closed_slow() const { return closed_slow_; }
    std::uint64_t closed_invalid() const { return closed_invalid_; }

  private:
    using Socket = std::intptr_t;  // an int on Linux, a SOCKET on Windows; -1: none
    static constexpr Socket kNone = -1;

    Socket open(bool stream, int port) const;
    bool datagram(int port, const std::uint8_t* data, std::size_t octets) const;
    std::size_t send_stream(const Bytes& data, const std::vector<std::size_t>& ends);
    void receive();
    void accept_one();
    void end_connection();
    bool cut_packets(Bytes& stream);
    void store(Bytes packet, std::int64_t at_ns);
    bool full();

    const TransportSettings settings_;
    Socket listener_ = kNone, sender_ = kNone, receiver_ = kNone;
    Socket connection_ = kNone;       // the thread opens and closes it, with sending_ held
    std::mutex sending_, arriving_;
    std::condition_variable changed_;  // connected_ or arrived_ has changed; with arriving_
    std::atomic<bool> connected_{false}, stop_{false}, finishing_{false};
    std::atomic<std::uint64_t> closed_slow_{0}, closed_invalid_{0};
    std::deque<Arrival> arrived_;
    std::thread thread_;
};

}  // namespace sms::link
