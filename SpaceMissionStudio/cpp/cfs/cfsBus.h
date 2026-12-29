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

/// The connection of a run to the Software Bus of NASA cFS, through its apps
/// CI_LAB and TO_LAB (docs/cfs/CFS_PLAN.md). The modules of a run use it in the
/// steps; Python uses it before and after the run, and reads what it shows at any time.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#ifndef SWIG
#include "cfs_message.h"
#include "spread.hpp"
#include "transport.hpp"
#endif

/// @brief The sockets, what has come from cFS, and the clock of cFS against that of the run.
class CfsBus {
  public:
    CfsBus();
    ~CfsBus();
    CfsBus(const CfsBus&) = delete;
    CfsBus& operator=(const CfsBus&) = delete;

    /// @brief Opens the sockets on 127.0.0.1. Fails when another program has the telemetry port.
    /// @param commandPort where CI_LAB takes the messages
    /// @param telemetryPort where TO_LAB sends them
    /// @param copyPort where another program gets a copy of each one; 0: none
    void open(int commandPort, int telemetryPort, int copyPort);
    /// @brief Closes them. What was seen stays.
    void close();

    // Before and after a run.

    /// @brief Sends a command.
    /// @param id its message ID
    /// @param function its function code
    /// @param arguments their octets as hexadecimal digits, as they are in the memory of cFS
    /// @return whether the computer took it; the answer of cFS shows whether cFS did
    bool command(int id, int function, const std::string& arguments);
    /// @brief The next message with an ID, while other threads of Python go on.
    /// @param id its message ID
    /// @param limitS how long to wait for it [s]
    /// @return its octets as hexadecimal digits; "" when none came
    std::string waitFor(int id, double limitS);

    // What a person sees, from any thread.

    /// @brief How long cFS has not answered. After the run it stays as it was at its end.
    /// @return from its last message to the last one that was sent [s]; below 0: none has ever come
    double silenceS() const;
    /// @brief The messages from cFS.
    /// @return a line for each ID: ID, how many, octets, seconds since the last one
    std::string received() const;
    /// @brief The messages to cFS.
    /// @return a line for each ID: ID, how many, octets
    std::string sent() const;
    /// @brief The last message with an ID, in either direction.
    /// @param id its message ID
    /// @return its octets as hexadecimal digits; "" when there was none
    std::string lastMessage(int id) const;
    /// @brief The last LinesKept events of the apps of cFS.
    /// @return a line for each: simulation time [ns], app, number, kind, text
    std::string events() const;
    /// @brief The last LinesKept commands to the adapter.
    /// @return a line for each: simulation time [ns], name, arguments, result
    std::string commands() const;
    /// @brief The time of cFS against that of the run.
    /// @return a line for each measurement: simulation time [ns], cFS minus run [ns]
    std::string clock() const;
    /// @brief Messages from cFS with a wrong layout. They are not used.
    /// @return their number
    std::uint64_t wrongMessages() const;
    /// @brief What was wrong with the last of them.
    /// @return the text; "" when there was none
    std::string lastProblem() const;
    /// @brief Messages that the computer did not take.
    /// @return their number
    std::uint64_t notSent() const;
    /// @brief How many lines events() and commands() have at most.
    static constexpr std::size_t LinesKept = 1000;

#ifndef SWIG
    using Bytes = sms::link::Bytes;

    bool is_open() const { return transport_ != nullptr; }

    /// The time of cFS when the clock of the run is at 0, and that moment on the monotonic clock.
    void start_clock(std::uint32_t seconds, std::int64_t origin_ns);
    sms_cfs_time time_at(std::uint64_t run_ns) const;
    std::int64_t origin_ns() const { return origin_ns_; }

    /// The next count of the messages with `id`.
    std::uint16_t next_count(std::uint16_t id) { return counts_[id]++; }
    /// Sends one whole message.
    bool send(const Bytes& message);
    bool command(std::uint16_t id, std::uint8_t function, const void* arguments, std::size_t octets);

    /// Takes in what has arrived: counts it, reads the events and the time of cFS, and keeps the rest for next().
    void receive(std::uint64_t run_ns);
    /// The next message with `id` that receive() kept; empty: none.
    Bytes next(std::uint16_t id);
    /// Which messages receive() keeps for next(). Without it, all of them.
    void keep_only(std::vector<std::uint16_t> ids);
    /// The next message with `id`; empty: none came until the deadline.
    sms::link::Arrival wait_for(std::uint16_t id, std::int64_t deadline_ns, std::uint64_t run_ns);

    /// Asks cFS for its time; the answer goes into clock(), and shows that cFS is there.
    void ask_time();
    /// A command to the adapter, for commands().
    void note_command(std::string line);
#endif

  private:
#ifndef SWIG
    struct Seen {
        std::uint64_t count = 0;
        std::int64_t at_ns = 0;
        Bytes last;
    };

    bool good(const sms::link::Arrival& arrival);
    void read_time(const sms::link::Arrival& arrival, std::uint64_t run_ns);
    void read_event(const Bytes& message, std::uint64_t run_ns);

    std::unique_ptr<sms::link::Transport> transport_;
    std::map<std::uint16_t, std::uint16_t> counts_;
    std::vector<std::uint16_t> kept_ids_;
    std::deque<sms::link::Arrival> waiting_;
    std::uint32_t start_seconds_ = 0;
    std::int64_t origin_ns_ = 0;  // 0: the clock of the run does not go with real time
    std::int64_t window_until_ns_ = 0, best_ns_ = 0;
    bool window_open_ = false;

    mutable std::mutex shown_;  // held for each change of what follows
    std::map<std::uint16_t, Seen> received_, sent_;
    std::deque<std::string> events_, commands_;
    std::string clock_, problem_;
    std::int64_t last_ns_ = 0, last_sent_ns_ = 0;
    std::uint64_t wrong_ = 0, not_sent_ = 0;
#endif
};
