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

/// The record of a run with cFS: a text file with a line for each message, and
/// its reader for a run that repeats it without cFS (docs/cfs/CFS_PLAN.md, section 11).
#pragma once

#include "transport.hpp"

#include <condition_variable>
#include <cstdint>
#include <deque>
#include <fstream>
#include <mutex>
#include <string>
#include <thread>

namespace sms::cfs {

/// Which way a message went, and when.
enum class Way : char {
    Sent = '>',        ///< to cFS
    Before = '<',      ///< from cFS, there before the models of the step
    After = '+',       ///< from cFS, there after the models of the step: the next step has it first
    ClockStart = '=',  ///< no message: the clock of the run starts
};

/// Adds lines to a file that is there. A thread of its own writes them, so a step never waits for the disk.
class RecordWriter {
  public:
    explicit RecordWriter(const std::string& path);
    ~RecordWriter();
    RecordWriter(const RecordWriter&) = delete;
    RecordWriter& operator=(const RecordWriter&) = delete;

    void add(std::uint64_t run_ns, Way way, std::int64_t clock_ns, const std::string& rest);
    bool failed() const;

  private:
    void work();

    std::ofstream file_;
    std::string waiting_;
    bool stop_ = false, failed_ = false;
    mutable std::mutex shown_;
    std::condition_variable changed_;
    std::thread thread_;
};

/// What a repeat needs from the record.
struct Record {
    struct Line {
        std::uint64_t run_ns = 0;
        Way way = Way::Before;
        sms::link::Arrival arrival;  ///< ClockStart: only the time on the monotonic clock
        std::uint32_t seconds = 0;   ///< ClockStart: what cFS shows then
        bool set = false;            ///< ClockStart: whether cFS took this time
    };

    std::deque<Line> lines;      ///< without those to cFS: the run makes them again
    std::uint64_t end_ns = 0;  ///< the time of the last line, also of one to cFS
};

/// Throws std::runtime_error with the number of a line that it cannot read. A last line without its end is left out: the run was killed
/// while it wrote it.
Record read_record(const std::string& path);

/// Octets as hexadecimal digits, two for each.
std::string hexadecimal(const sms::link::Bytes& octets);
/// The other way. False when `text` has anything else; `octets` then has what comes before it.
bool from_hexadecimal(const std::string& text, sms::link::Bytes& octets);

}  // namespace sms::cfs
