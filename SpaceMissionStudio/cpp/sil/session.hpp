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

/// The steps of a session with a program, after its handshake (SIL_CONTRACT.md): the frames, the time limits, the events
/// and what a step took.
#pragma once

#include "frames.hpp"
#include "silStream.h"

#include <atomic>
#include <chrono>
#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace sms::sil {

inline double seconds(std::chrono::steady_clock::duration time) { return std::chrono::duration<double>(time).count(); }

/// The run cannot go on.
struct Failure {
    std::string text;
    bool closed = false, contract = false;
};

struct Event {
    std::uint64_t time_ns;
    int severity;
    std::string name, text;
};

struct Session {
    using Clock = std::chrono::steady_clock;

    struct Frame {
        Type type;
        std::uint32_t sequence;
        std::uint64_t time_ns;
        Bytes payload;
    };

    /// `silent_s`: how long the program may say nothing; `late_s`: when an answer is too late. Below 0: no limit [s].
    void start(SilStream* stream, int speaks, std::uint32_t next, double silent_s, double late_s);
    /// Does `act`; what stops it is then in `failed`, and Basilisk gets its error.
    void run(const std::function<void()>& act);

    void reset(std::uint64_t time_ns, const std::vector<Payload>& with);
    /// Sends `last_inputs`. Whether the program answered in time; its answer is then in `answer`.
    bool step(std::uint64_t time_ns);

    std::uint32_t send(Type type);
    /// The program gets the reason too, when it still listens.
    [[noreturn]] void broken(const std::string& why);
    /// The answer to the frame `number`, or nothing at the end of the limit. `working`: the limit counts from the last
    /// late answer to an earlier step, because a program that sends those is at work.
    std::optional<Frame> await(Type type, std::uint32_t number, std::uint64_t time_ns, double limit_s, bool working);

    SilStream* link = nullptr;
    std::uint16_t version = 1;
    std::uint32_t sequence = 0;
    double step_s = -1.0, deadline_s = -1.0;  // [s]
    FrameWriter frame{1};
    std::vector<Port> input_ports, reply_ports;

    int last_sent = 0;  // 1: RESET, 2: STEP
    std::uint64_t last_time_ns = 0, late = 0, events_left_out = 0;
    std::vector<Payload> last_inputs, answer;
    std::uint64_t execution_ns = 0;
    double trip_ns = 0.0;
    std::vector<Event> events;
    Clock::time_point heard;
    std::optional<Failure> failed;
    std::atomic<bool> stopped{false};

  private:
    Stream& stream() const;
    /// The next frame, or nothing at the end of the limit.
    std::optional<Frame> receive(double limit_s);
    /// The next frame that is no EVENT. The limit is an end here: events do not make it later.
    std::optional<Frame> receive_answer(double limit_s, Clock::time_point since);
    void keep_event(const Frame& from);
};

}  // namespace sms::sil
