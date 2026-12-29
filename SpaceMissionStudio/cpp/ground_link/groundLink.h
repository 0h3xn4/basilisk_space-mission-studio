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

/// One spacecraft's link to a ground tool, for a whole run
/// (docs/models/ground-link.md). The modules of a run use it; a long run has
/// new modules in each of its segments and keeps the link.
#pragma once

#include "architecture/messaging/msgHeader.h"

#include "packet.hpp"

#include <cstddef>
#include <cstdint>
#include <deque>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

namespace sms::link {
class Transport;
}

/// @brief The connection, the counters and the clock that the packets of a run share.
///
/// Without open() the packets are made and counted as not sent.
class GroundLink {
  public:
    /// @brief The numbers of the packet LINK_STATUS, in its order.
    enum Counter { PacketsSent, PacketsNotSent, CommandsAccepted, CommandsRefused, CounterCount };

    GroundLink();
    ~GroundLink();
    GroundLink(const GroundLink&) = delete;
    GroundLink& operator=(const GroundLink&) = delete;

    /// @brief Opens the sockets on 127.0.0.1. Fails when another program has a port.
    /// @param tcp TCP, where the ground tool connects to `port`; else UDP, where the packets go to it
    /// @param port the port of the telemetry
    /// @param commandPort UDP only: where commands arrive; 0 for none
    /// @param sendLimitS a step that waits longer than this for the ground tool ends its connection [s]
    void open(bool tcp, int port, int commandPort, double sendLimitS);
    /// @brief Waits for a ground tool to connect.
    /// @param limitS how long [s]
    /// @return whether one is connected; true at once over UDP
    bool waitForGroundTool(double limitS);
    /// @brief Whether a ground tool is connected; over UDP whether the link is open.
    /// @return the answer
    bool connected() const;
    /// @brief Ends the connection once the last packets have gone out.
    void close();

    /// @brief The start of the run as TAI since 1958-01-01.
    /// @param taiStartNs the time in ns
    void setStart(std::uint64_t taiStartNs) { taiStartNs_ = taiStartNs; }

    /// @brief A counter of LINK_STATUS.
    /// @param which its number
    /// @return its value
    std::uint64_t counter(int which) const;
    /// @brief Where a counter is, for GroundTelemetry::addValue.
    /// @param which its number
    /// @return the address
    std::uint64_t counterAddress(int which) const { return address(&counters_.at(static_cast<std::size_t>(which))); }
    /// @brief The header of a message that is always written, for GroundTelemetry::addValue.
    /// @return the address
    std::uint64_t writtenHeader() const { return address(&written_); }

    /// @brief Commands that came after the last step, so none of them acted; known after close().
    /// @return their number
    std::uint64_t commandsLate() const { return commandsLate_; }

    /// @brief An event of a flight software program, which goes out in this step.
    /// @param severity the number of its severity
    /// @param text what happened
    void addProgramEvent(int severity, const std::string& text) { events_.push_back({severity, text}); }

    /// @brief Connections that ended because the ground tool was slower than the limit.
    /// @return their number
    std::uint64_t closedSlow() const;
    /// @brief Connections that ended because the ground tool sent bytes that are no packet.
    /// @return their number
    std::uint64_t closedInvalid() const;

    // What a person sees while the run goes on. Another thread may ask for it: a step waits for no more than a copy.

    /// @brief The packets of an APID that went out.
    /// @param apid the identifier
    /// @return their number
    std::uint64_t packetsOf(int apid) const;
    /// @brief The last packet of an APID, also when it did not go out.
    /// @param apid the identifier
    /// @return its bytes as hexadecimal digits; "" when there was none
    std::string lastPacketOf(int apid) const;
    /// @brief Every command that came, in its order.
    /// @return their number
    std::uint64_t commandsSeen() const;
    /// @brief The last CommandsKept of them.
    /// @return a line for each: refusal, bad argument, code, then the line of the record
    std::string lastCommands() const;
    /// @brief How many commands lastCommands() has at most.
    static constexpr std::size_t CommandsKept = 500;

#ifndef SWIG
    /// The packets of `apid` so far.
    sms::link::Stream& stream(std::uint16_t apid) { return streams_[apid]; }
    /// The time of a packet at `simulationNs` from the start of the run.
    sms::link::Time timeAt(std::uint64_t simulationNs) const { return {simulationNs, taiStartNs_ + simulationNs}; }
    /// The packets that have arrived since the last call.
    std::deque<std::vector<std::uint8_t>> take();
    /// Adds 1 to a counter.
    void count(Counter which);
    /// Keeps a line for lastCommands().
    void noteCommand(std::string line);
    /// The program's events since the last call: the severity and the text of each.
    std::vector<std::pair<int, std::string>> takeEvents() { return std::exchange(events_, {}); }
    /// Sends the packets in `data`, each up to its entry in `ends`, and counts them.
    void send(const std::vector<std::uint8_t>& data, const std::vector<std::size_t>& ends);
#endif

  private:
    struct Seen {
        std::uint64_t sent = 0;
        std::vector<std::uint8_t> last;
    };

    static std::uint64_t address(const void* what) { return reinterpret_cast<std::uintptr_t>(what); }

    std::unique_ptr<sms::link::Transport> transport_;
    std::map<std::uint16_t, sms::link::Stream> streams_;
    std::vector<std::uint64_t> counters_;
    std::uint64_t taiStartNs_ = 0, closedSlow_ = 0, closedInvalid_ = 0, commandsLate_ = 0;
    std::vector<std::pair<int, std::string>> events_;
    MsgHeader written_{};
    // The step changes these and transport_ only with it held; it reads them without it.
    mutable std::mutex shown_;
    std::map<std::uint16_t, Seen> seen_;
    std::deque<std::string> lastCommands_;
    std::uint64_t commandsSeen_ = 0;
};
