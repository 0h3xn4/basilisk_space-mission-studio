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

#include "modeSwitch.h"

#include "architecture/utilities/bskLogging.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <optional>

namespace {

constexpr double kPi = 3.14159265358979323846;

double norm(const double* v) { return std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); }
double degrees(double rad) { return rad * (180.0 / kPi); }

}  // namespace

void ModeSwitch::addTransition(int from, int to, int signal, bool above, double value, double holdS)
{
    const int modes = static_cast<int>(guidance_.size());
    if (from < AnyMode || from >= modes || to < 0 || to >= modes || signal < PointingError || signal > ElapsedTime) {
        throw BasiliskError("mode switch: a transition is between modes that are there");
    }
    transitions_.push_back({from, to, signal, above, value, holdS});
}

void ModeSwitch::Reset(std::uint64_t currentSimNanos)
{
    active = 0;
    since_s_ = static_cast<double>(currentSimNanos) / 1.0e9;
    held_from_.clear();
    switchLog.clear();
    dueLog.clear();
    told_ = false;
}

double ModeSwitch::error_deg()
{
    return degrees(4.0 * std::atan(norm(guidance_[static_cast<std::size_t>(active)]->guidInMsg().sigma_BR)));
}

double ModeSwitch::signal(int which, double t)
{
    switch (which) {
    case PointingError:
        return error_deg();
    case BodyRate:
        return degrees(norm(navInMsg().omega_BN_B));
    case WheelSpeed: {
        const RWSpeedMsgPayload speeds = rwSpeedsInMsg();
        double largest = 0.0;
        for (std::size_t i = 0; i < wheel_limits_rad_s.size(); ++i) {
            largest = std::max(largest, std::fabs(speeds.wheelSpeeds[i]) / wheel_limits_rad_s[i]);
        }
        return largest;
    }
    case Battery:
        return batteryInMsg().storageLevel / battery_capacity_ws;
    case Sunlight:
        return eclipseInMsg().shadowFactor;
    case TimeInMode:
        return t - since_s_;
    default:
        return t;
    }
}

/// For the app LC. A signal of a device that this spacecraft has, or that no transition looks at, may have no message.
void ModeSwitch::read_signals(double t)
{
    signals_.fill(std::numeric_limits<float>::quiet_NaN());
    const bool there[Signals] = {true, navInMsg.isLinked(), rwSpeedsInMsg.isLinked(), batteryInMsg.isLinked(),
                                 eclipseInMsg.isLinked(), true, true};
    for (int i = 0; i < Signals; ++i) {
        if (there[i]) {
            signals_[static_cast<std::size_t>(i)] = static_cast<float>(signal(i, t));
        }
    }
}

/// Whether the condition of the transition has held for long enough.
bool ModeSwitch::due(std::size_t index, double t)
{
    const Transition& transition = transitions_[index];
    const double value = signal(transition.signal, t);
    if (!(transition.above ? value > transition.value : value < transition.value)) {
        held_from_.erase(index);
        return false;
    }
    return t - held_from_.emplace(index, t).first->second >= transition.hold_s - 1.0e-9;
}

void ModeSwitch::start(int mode, int transition, double t)
{
    active = mode;
    since_s_ = t;
    held_from_.clear();
    told_ = false;
    switchLog.insert(switchLog.end(), {t, static_cast<double>(transition), static_cast<double>(mode)});
}

void ModeSwitch::command(int mode, std::uint64_t currentSimNanos)
{
    if (mode != active) {
        start(mode, -1, static_cast<double>(currentSimNanos) / 1.0e9);
    }
}

void ModeSwitch::UpdateState(std::uint64_t currentSimNanos)
{
    const double t = static_cast<double>(currentSimNanos) / 1.0e9;  // exactly rounded, for the comparisons
    std::optional<std::size_t> first;
    for (std::size_t i = 0; i < transitions_.size(); ++i) {  // all of them: each counts for how long it has held
        const Transition& transition = transitions_[i];
        if ((transition.from == AnyMode || transition.from == active) && transition.to != active && due(i, t) && !first) {
            first = i;
        }
    }
    if (first && decides) {
        start(transitions_[*first].to, static_cast<int>(*first), t);
    } else if (first && !told_) {
        told_ = true;
        dueLog.insert(dueLog.end(), {t, static_cast<double>(*first)});
    }
    read_signals(t);
    AttGuidMsgPayload guidance = guidance_[static_cast<std::size_t>(active)]->guidInMsg();
    attGuidOutMsg.write(&guidance, moduleID, currentSimNanos);
    if (record_interval_s <= 0.0 || !logged_ || t - last_log_s_ >= record_interval_s - 1.0e-6) {
        logged_ = true;
        last_log_s_ = t;
        tLog.push_back(t);
        modeLog.push_back(active);
        pointingErrorDegLog.push_back(error_deg());
    }
}
