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

/// The faults at the boundary of a run with a program, on a schedule: the
/// same as FaultSchedule of sil/faults.py, which says what each kind does.
#pragma once

#include "numbers.hpp"

#include <deque>
#include <stdexcept>
#include <vector>

namespace sms::sil {

enum class FaultKind : std::uint8_t { Frozen, Dropped, Bias, Noise, Delay, DroppedStep, StuckCommand };

class Fault {
  public:
    Fault(FaultKind what, double from_s, double to_s, double by, std::size_t delay)
        : kind(what), start_s(from_s), end_s(to_s), value(by), delay_steps(delay)
    {
    }

    FaultKind kind;
    double start_s, end_s;  // [s]; the end is infinite for a fault without one
    double value;
    std::size_t delay_steps;
    std::size_t port = 0;
    std::vector<std::size_t> offsets;  // of the numbers; none: the whole port
    Kind type = Kind::None;
    std::vector<double> noise;  // from NumPy, for all steps in which it can act
    std::uint64_t steps = 0;      // in which it acted

    bool active(double time_s) const { return start_s <= time_s && time_s < end_s; }
    bool holds() const { return held_.known; }

    void apply(Payload& payload, double time_s)
    {
        Value now = value_of(payload);
        if (kind == FaultKind::Delay) {
            past_.push_back(now);
            if (past_.size() > delay_steps + 1) {
                past_.pop_front();
            }
        }
        if (!active(time_s)) {
            held_ = {};
            return;
        }
        ++steps;
        switch (kind) {
        case FaultKind::Dropped:
            payload.reset();
            break;
        case FaultKind::Frozen:
        case FaultKind::StuckCommand:
            if (!held_.known) {
                held_ = now;
            }
            put_value(payload, held_);
            break;
        case FaultKind::Delay:
            put_value(payload, past_.front());
            break;
        default:
            if (payload) {
                for (double& number : now.numbers) {
                    number += kind == FaultKind::Bias ? value : next_noise();
                }
                put_value(payload, now);
            }
        }
    }

  private:
    struct Value {
        bool known = false;  // false: the port was not written
        Bytes whole{};
        std::vector<double> numbers{};
    };

    double next_noise()
    {
        if (used_ >= noise.size()) {
            throw std::runtime_error("the run has more steps than its noise was made for");
        }
        return noise[used_++];
    }

    Value value_of(const Payload& payload) const
    {
        Value found;
        if (payload) {
            found.known = true;
            if (type == Kind::None) {
                found.whole = *payload;
            }
            for (const std::size_t offset : offsets) {
                found.numbers.push_back(read(type, payload->data() + offset));
            }
        }
        return found;
    }

    void put_value(Payload& payload, const Value& value_now) const
    {
        if (type == Kind::None) {
            if (value_now.known) {
                payload = value_now.whole;
            } else {
                payload.reset();
            }
        } else if (payload && value_now.known) {
            for (std::size_t i = 0; i < offsets.size(); ++i) {
                write(type, payload->data() + offsets[i], value_now.numbers[i]);
            }
        }
    }

    Value held_;
    std::deque<Value> past_;
    std::size_t used_ = 0;
};

}  // namespace sms::sil
