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
#include "missionPlan.h"

#include "numbers.hpp"
#include "rotations.hpp"

#include <algorithm>
#include <cmath>
#include <iterator>

using namespace sms::steps;

PlanDevice::PlanDevice()
{
    write(false, 0, 0);
}

void PlanDevice::addInterval(double from, double to, int activity)
{
    intervals_.push_back({ from, to, activity });
}

int PlanDevice::activity(double t) const
{
    const auto on = std::find_if(intervals_.begin(), intervals_.end(),
                                 [t](const Interval& one) { return one.from <= t && t < one.to; });
    return on == intervals_.end() ? -1 : on->activity;
}

void PlanDevice::write(bool on, int64_t module, uint64_t now)
{
    DeviceCmdMsgPayload command{};
    command.deviceCmd = on ? 1 : 0;
    DeviceStatusMsgPayload status{};
    status.deviceStatus = on ? deviceState::On : deviceState::Off;
    commandOutMsg.write(&command, module, now);
    statusOutMsg.write(&status, module, now);
}

PlanTimeline::PlanTimeline()
{
    GroundStateMsgPayload nothing{};
    targetStateOutMsg.write(&nothing, 0, 0);
    stationStateOutMsg.write(&nothing, 0, 0);
}

void PlanTimeline::addSegment(double from, double to, int mode, int activity, const std::vector<double>& site,
                              const std::vector<double>& sigma)
{
    segments_.push_back({ from, to, mode, activity,
                          site.empty() ? std::nullopt : std::optional<Vector>(fromPython(site)), sigma });
}

void PlanTimeline::addLoad(double from, double to, double watts)
{
    loads_.push_back({ from, to, watts });
}

void PlanTimeline::setModes(int target, int station, int inertial, int safe)
{
    target_ = target;
    station_ = station;
    inertial_ = inertial;
    safe_ = safe;
}

void PlanTimeline::power(double) {}
void PlanTimeline::attitude(const std::vector<double>&) {}

void PlanTimeline::setPower(double watts)
{
    if (watts_ != watts) {
        watts_ = watts;
        power(watts);
    }
}

void PlanTimeline::Reset(uint64_t)
{
    setPower(0.0);
}

/// The one whose time it is, of the last that started.
const PlanTimeline::Segment* PlanTimeline::segment(double t) const
{
    const auto next = std::upper_bound(segments_.begin(), segments_.end(), t,
                                       [](double time, const Segment& one) { return time < one.from; });
    if (next == segments_.begin() || t >= std::prev(next)->to) {
        return nullptr;
    }
    return &*std::prev(next);
}

/// The sum of the powers with what its roundings leave out, as Python's `sum`.
double PlanTimeline::load(double t) const
{
    double high = 0.0, low = 0.0; // [W]
    for (const Load& one : loads_) {
        if (one.from <= t && t < one.to) {
            const double sum = high + one.watts;
            low += std::abs(high) >= std::abs(one.watts) ? (high - sum) + one.watts : (one.watts - sum) + high;
            high = sum;
        }
    }
    return high + low;
}

void PlanTimeline::contingency(double t)
{
    const int before = state;
    if (usesBattery && batteryCapacityWs != 0.0) {
        const double charge = batteryInMsg().storageLevel / batteryCapacityWs;
        if (state == Safe) {
            state = charge >= recoverSoc ? None : Safe;
        } else if (charge < safeModeSoc) {
            state = Safe;
        }
    }
    if (state != Safe && usesMemory && storageCapacityBits != 0.0) {
        state = storageInMsg().storageLevel / storageCapacityBits >= memoryFraction ? Memory : None;
    }
    if (state != before) {
        firings_.insert(firings_.end(), { t, static_cast<double>(state) });
    }
}

bool PlanTimeline::drops(int activity) const
{
    return activity >= 0 && (state == Safe || (state == Memory && dropped_[static_cast<std::size_t>(activity)]));
}

GroundStateMsgPayload PlanTimeline::siteState(const Vector& site, const SpicePlanetStateMsgPayload& planet) const
{
    const Vector fromCentre = transposedProduct(matrix(planet.J20002Pfix), site); // [m]
    const Vector up = over(fromCentre, norm(fromCentre));
    GroundStateMsgPayload out{};
    for (std::size_t i = 0; i < 3; ++i) {
        out.r_LP_N[i] = fromCentre[i];
        out.r_LN_N[i] = planet.PositionVector[i] + fromCentre[i];
        out.rHat_LP_N[i] = up[i];
    }
    return out;
}

void PlanTimeline::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    contingency(t);
    const Segment* now = segment(t);
    if (now != nullptr && drops(now->activity)) {
        skipped_.insert(now->activity);
        now = nullptr;
    }
    if (state == Safe) {
        modeNumber = safe_;
        activity = -1;
    } else if (now == nullptr) {
        modeNumber = defaultMode;
        activity = -1;
    } else {
        modeNumber = now->mode;
        activity = now->activity;
        if ((now->mode == target_ || now->mode == station_) && now->site) {
            GroundStateMsgPayload site = siteState(*now->site, planetInMsg());
            (now->mode == target_ ? targetStateOutMsg : stationStateOutMsg).write(&site, moduleID, CurrentSimNanos);
        }
        if (now->mode == inertial_ && !now->sigma.empty() && now->sigma != sigma_) {
            sigma_ = now->sigma;
            attitude(sigma_);
        }
    }
    for (PlanDevice* device : devices_) {
        const int by = device->activity(t);
        device->write(by >= 0 && !drops(by), moduleID, CurrentSimNanos);
    }
    setPower(state == Safe ? 0.0 : load(t));
}

void PlanGuidance::setPlan(PlanTimeline* plan, int modes)
{
    plan_ = plan;
    guidLinks.resize(static_cast<std::size_t>(modes));
}

void PlanGuidance::UpdateState(uint64_t CurrentSimNanos)
{
    auto& link = guidLinks[static_cast<std::size_t>(plan_->modeNumber)];
    const AttGuidMsgPayload guidance =
      link.isLinked() ? link() : guidLinks[static_cast<std::size_t>(plan_->defaultMode)]();
    send(attGuidOutMsg, guidance, CurrentSimNanos);
    const double t = seconds(CurrentSimNanos);
    if (due(t)) {
        record("tLog", t);
        record("modeLog", plan_->modeNumber);
        record("activityLog", plan_->activity);
        record("pointingErrorDegLog", degrees(4.0 * std::atan(norm(vector(guidance.sigma_BR)))));
        record("contingencyLog", plan_->state);
    }
}
