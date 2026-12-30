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
#include "stationKeeping.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

constexpr double unknown = std::numeric_limits<double>::quiet_NaN();
enum State { idle, burnOut, drift, burnBack };

} // namespace

void StationKeeping::decided(double, double) {}
void StationKeeping::held(double, double, bool) {}

void StationKeeping::Reset(uint64_t CurrentSimNanos)
{
    burnOn = floorBurn_ = false;
    smooth_.reset();
    last_ = seconds(CurrentSimNanos);
    altitudes_.clear();
    start_.reset();
    push({}, CurrentSimNanos);
}

bool StationKeeping::followerBurns(double altitude, bool full)
{
    if (reference_ == nullptr || !reference_->smooth_) {
        floorBurn_ = false;
        return false;
    }
    if (reference_->burnOn) {
        floorBurn_ = false;
        return true;
    }
    floorBurn_ = burnOn && floorBurn_ ? altitude < *reference_->smooth_
                                      : full && altitude < *reference_->smooth_ - deadband;
    return floorBurn_;
}

void StationKeeping::keep(double t, double altitude, double smooth)
{
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    record("altLog", altitude);
    record("smoothAltLog", smooth);
    record("burnLog", burned_ ? 1.0 : 0.0);
    record("propellantLog", propellant);
    record("deltaVLog", cumulativeDeltaV);
    burned_ = false;
}

void StationKeeping::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload spacecraft = scStateInMsg();
    const Vector r = vector(spacecraft.r_BN_N); // [m]
    const Vector v = vector(spacecraft.v_BN_N); // [m/s]
    if (!(finite(r) && finite(v) && norm(v) > 0.0)) {
        push({}, CurrentSimNanos);
        keep(t, unknown, unknown);
        return;
    }
    const double altitude = norm(r) - rPlanet;
    if (!start_) {
        start_ = t;
    }
    altitudes_.add(t, altitude, smoothingWindowS);
    const double smooth = altitudes_.mean();
    const bool full = t - *start_ >= smoothingWindowS; // a part of an orbit would show its oscillation as a decay
    smooth_ = smooth;
    const bool before = burnOn;
    if (formationFollower) {
        burnOn = followerBurns(smooth, full);
    } else if (!burnOn && full && smooth < nominalAlt - deadband) {
        burnOn = true;
    } else if (burnOn && smooth >= nominalAlt) {
        burnOn = false;
    }
    if (debugRun && burnOn != before) {
        decided(t, smooth);
    }

    const bool inSun = lit(t);
    if (eclipseInMsg.isLinked()) {
        if (debugRun && burnOn && sunBefore_ && *sunBefore_ != inSun) {
            held(t, *light_, inSun);
        }
        sunBefore_ = inSun;
    }

    if (burnOn && !burnWasOn_) {
        thruster.reset();
    }
    burnWasOn_ = burnOn;
    const double whole = mass(); // [kg]
    double thrust = 0.0;         // [N]
    if (burnOn && propellant <= 1e-9) {
        runDry(t);
    } else if (burnOn || thruster.ownedBy(this)) {
        thrust = thruster
                     .fire({ this, burnOn, std::nullopt, 1.0, thrustN, whole, step, inSun, argumentOfLatitude(r, v),
                             norm(v), std::sqrt(mu / std::pow(rPlanet + nominalAlt, 3.0)) })
                     .thrust;
    }
    if (thrust > 0.0) {
        cumulativeDeltaV += thrust / whole * step;
        burned_ = true;
    }
    burn(propellant, thrust, step);
    push(thrust > 0.0 ? times(over(v, norm(v)), thrust) : Vector{}, CurrentSimNanos);
    keep(t, altitude, smooth);
}

double Schedule::at(double t) const
{
    if (interval <= 0.0 || targets.size() == 1) {
        return targets.front();
    }
    const auto index = static_cast<std::size_t>(std::max(floorDivided(t, interval), 0.0));
    return targets[std::min(index, targets.size() - 1)];
}

void FollowerController::pushFollower(const Vector& force, uint64_t now)
{
    CmdForceInertialMsgPayload payload = station_->forceOutMsg.zeroMsgPayload;
    std::copy(force.begin(), force.end(), payload.forceRequestInertial);
    station_->forceOutMsg.write(&payload, moduleID, now);
}

void PhasingKeeping::decided(double, int, bool, double, double, bool) {}
void PhasingKeeping::suspended(int, double, double) {}

void PhasingKeeping::setSchedule(const std::vector<double>& targets, double interval)
{
    schedule_ = { targets, interval };
}

void PhasingKeeping::Reset(uint64_t CurrentSimNanos)
{
    state = idle;
    last_ = seconds(CurrentSimNanos);
    doneDv_ = 0.0;
    errors_.clear();
    relatives_.clear();
    firstError_ = lastTarget_ = plannedDeltaA = secondDv_ = 0.0;
    cycles_ = 0;
    suspendedDueToNonConvergence = trimOnly_ = false;
    start_.reset();
    quiet_.reset();
    pushFollower({}, CurrentSimNanos);
}

double PhasingKeeping::shortestDeltaA()
{
    const double whole = dryMass + station_->propellant; // [kg]
    return 2.0 * aNom * station_->thruster.shortestDeltaV(thrustN, whole) / std::sqrt(mu / aNom);
}

void PhasingKeeping::startBurn(double deltaA)
{
    const double speed = std::sqrt(mu / aNom); // [m/s] of a circular orbit
    double deltaV = deltaA / aNom * speed / 2.0;
    secondDv_ = 0.0;
    const double shortestA = shortestDeltaA();
    const double shortest = shortestA / aNom * speed / 2.0; // [m/s]
    const double rounded = std::min(std::abs(deltaA), shortestA - std::abs(deltaA));
    if (0.0 < std::abs(deltaV) && std::abs(deltaV) < shortest * (1.0 - 1e-6) && rounded > relativeSmaTrimM) {
        secondDv_ = -std::copysign(shortest, deltaV); // finer than one firing: two, whose difference it is
        deltaV = std::copysign(shortest + std::abs(deltaV), deltaV);
    }
    targetDv_ = std::abs(deltaV);
    sign_ = deltaV >= 0.0 ? 1.0 : -1.0;
    doneDv_ = 0.0;
}

bool PhasingKeeping::burnComplete()
{
    if (doneDv_ < targetDv_ * (1.0 - 1e-9)) {
        return false;
    }
    if (secondDv_ != 0.0) {
        targetDv_ = std::abs(secondDv_);
        sign_ = secondDv_ > 0.0 ? 1.0 : -1.0;
        secondDv_ = doneDv_ = 0.0;
        return false;
    }
    return true;
}

void PhasingKeeping::keep(double t, double error, double relative)
{
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    record("errorDegLog", error);
    record("stateLog", state);
    record("propellantLog", station_->propellant);
    record("deltaVLog", cumulativeDeltaV);
    record("relativeSmaLog", relative);
}

void PhasingKeeping::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload chief = scStateInMsgA();
    const SCStatesMsgPayload follower = scStateInMsgB();
    const Vector rA = vector(chief.r_BN_N), vA = vector(chief.v_BN_N);
    const Vector rB = vector(follower.r_BN_N), vB = vector(follower.v_BN_N);
    if (!(finite(rA) && finite(vA) && norm(vA) > 0.0 && finite(rB) && finite(vB) && norm(vB) > 0.0
          && norm(cross(rA, vA)) > 0.0 && norm(cross(rB, vB)) > 0.0)) {
        pushFollower({}, CurrentSimNanos);
        keep(t, unknown, unknown);
        return;
    }
    const double latitudeA = argumentOfLatitude(rA, vA);
    const double latitudeB = argumentOfLatitude(rB, vB);
    if (!start_) {
        start_ = t;
    }
    if (!quiet_) {
        quiet_ = t;
    }
    relatives_.add(t, semiMajorAxis(rB, vB, mu) - semiMajorAxis(rA, vA, mu), smoothingWindowS);
    const double relative = relatives_.mean(); // [m]
    lastRelativeSmaM = relative;
    const bool settled = t - std::max(*start_, *quiet_) >= smoothingWindowS; // a whole orbit without thrust

    const double scheduled = schedule_.at(t);
    errors_.add(t, wrapped((latitudeB - latitudeA) - (state == idle ? scheduled : activeTarget)), smoothingWindowS);
    const double error = errors_.circularMean(); // [rad]
    const bool inSun = lit(t);

    if (heldByStation()) { // it changes this orbit now
        quiet_ = t;
        keep(t, degrees(error), relative);
        return;
    }
    if (state == idle && scheduled != lastTarget_) {
        suspendedDueToNonConvergence = false;
        cycles_ = 0;
        lastTarget_ = scheduled;
    }

    const int before = state;
    const bool suspendedBefore = suspendedDueToNonConvergence;
    bool wanted = false;
    const double meanMotion = std::sqrt(mu / std::pow(aNom, 3.0)); // [rad/s]
    if (state == idle) {
        if (std::abs(error) > toleranceFraction * std::abs(scheduled) && !suspendedDueToNonConvergence) {
            activeTarget = scheduled;
            firstError_ = error;
            double deltaA = error * aNom / (1.5 * meanMotion * correctionWindowS); // [m] that drifts it away
            const double shortest = shortestDeltaA();
            if (0.0 < std::abs(deltaA) && std::abs(deltaA) < shortest) {
                deltaA = std::copysign(shortest, deltaA);
            }
            plannedDeltaA = std::clamp(deltaA, -maxDeltaA, maxDeltaA);
            driftSign_ = plannedDeltaA >= 0.0 ? 1.0 : -1.0;
            driftStart_ = t;
            startBurn(plannedDeltaA - (settled ? relative : 0.0));
            trimOnly_ = false;
            state = burnOut;
        } else if (settled && std::abs(relative) > relativeSmaTrimM) { // something else moved one of the two
            plannedDeltaA = 0.0;
            startBurn(-relative);
            trimOnly_ = true;
            state = burnBack;
        }
    } else if (state == burnOut) {
        wanted = inSun;
        if (burnComplete()) {
            doneDv_ = 0.0;
            state = drift;
            wanted = false;
        }
    } else if (state == drift) {
        const bool crossed = error != 0.0 && (error > 0.0 ? 1.0 : -1.0) != driftSign_ && std::abs(error) < 0.5 * pi;
        if (std::abs(error) < restoreToleranceFraction * std::abs(activeTarget) || crossed || t - driftStart_ > maxDriftS) {
            startBurn(-(settled ? relative : plannedDeltaA));
            plannedDeltaA = 0.0;
            trimOnly_ = false;
            state = burnBack;
        } else if (settled
                   && std::abs(relative - plannedDeltaA) > std::max(relativeSmaTrimM, 0.5 * std::abs(plannedDeltaA))) {
            startBurn(plannedDeltaA - relative);
            state = burnOut;
        }
    } else if (state == burnBack) {
        wanted = inSun;
        if (burnComplete() && trimOnly_) {
            state = idle;
            trimOnly_ = wanted = false;
        } else if (burnComplete()) {
            state = idle;
            wanted = false;
            cycles_ = std::abs(error) > toleranceFraction * std::abs(activeTarget) ? cycles_ + 1 : 0;
            if (cycles_ >= maxNonConvergentCycles && !suspendedDueToNonConvergence) {
                suspendedDueToNonConvergence = true;
                suspended(cycles_, firstError_, error);
            }
        }
    }
    if (debugRun && (state != before || suspendedDueToNonConvergence != suspendedBefore)) {
        decided(t, before, suspendedBefore, error, relative, settled);
    }

    const double whole = mass(); // [kg]
    double thrust = 0.0;         // [N]
    if (state == burnOut || state == burnBack) {
        const auto firing = station_->thruster.fire({ this, wanted || station_->thruster.ownedBy(this),
                                                      std::max(targetDv_ - doneDv_, 0.0), sign_, thrustN, whole, step,
                                                      inSun, latitudeB, norm(vB), meanMotion });
        thrust = firing.thrust;
        if (firing.extra > 0.0) {
            targetDv_ += firing.extra;
        }
        if (firing.tooSmall) {
            targetDv_ = doneDv_;
        }
    }
    Vector force{};
    if (thrust > 0.0) {
        const double deltaV = thrust / whole * step;
        doneDv_ += deltaV;
        cumulativeDeltaV += deltaV;
        quiet_ = t;
        force = times(over(vB, norm(vB)), thrust * sign_);
    }
    burn(station_->propellant, thrust, step);
    pushFollower(force, CurrentSimNanos);
    keep(t, degrees(error), relative);
}

void ConstantThrust::setDirection(const std::vector<double>& direction)
{
    std::copy_n(direction.begin(), 3, direction_.begin());
}

void ConstantThrust::Reset(uint64_t CurrentSimNanos)
{
    last_ = seconds(CurrentSimNanos);
    push({}, CurrentSimNanos);
}

void ConstantThrust::keep(double t)
{
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    record("propellantLog", propellant);
    record("deltaVLog", cumulativeDeltaV);
}

void ConstantThrust::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload spacecraft = scStateInMsg();
    const Vector r = vector(spacecraft.r_BN_N); // [m]
    const Vector v = vector(spacecraft.v_BN_N); // [m/s]
    const Vector momentum = cross(r, v);
    if (!(finite(r) && finite(v) && norm(r) > 0.0 && norm(v) > 0.0 && norm(momentum) > 0.0)) {
        push({}, CurrentSimNanos);
        keep(t);
        return;
    }
    const Vector normal = over(momentum, norm(momentum));
    std::array<Vector, 3> axes;
    if (alongVelocity) {
        const Vector forward = over(v, norm(v));
        axes = { forward, normal, cross(forward, normal) };
    } else {
        const Vector outward = over(r, norm(r));
        axes = { outward, cross(normal, outward), normal };
    }
    const Vector direction = plus(plus(times(axes[0], direction_[0]), times(axes[1], direction_[1])),
                                  times(axes[2], direction_[2]));
    const double thrust = propellant > 1e-9 ? thrustN : 0.0;
    if (thrust > 0.0) {
        cumulativeDeltaV += thrust / mass() * step;
    }
    burn(propellant, thrust, step);
    push(times(direction, thrust), CurrentSimNanos);
    keep(t);
}
