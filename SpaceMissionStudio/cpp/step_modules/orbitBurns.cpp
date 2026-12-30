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
#include "orbitBurns.h"

#include "kepler.hpp"

#include <Eigen/QR>

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

constexpr double unknown = std::numeric_limits<double>::quiet_NaN();
constexpr double nothingLeft = 1.0e-12; // [m/s] of a finite burn: rounding of the clock

Vector stateOf(DynamicObject& spacecraft, const std::string& name)
{
    const Eigen::MatrixXd state = spacecraft.dynManager.getStateObject(name)->getState();
    return { state(0, 0), state(1, 0), state(2, 0) };
}

} // namespace

void GeoStationKeeping::eastWestPlanned(double, double, double, double) {}
void GeoStationKeeping::eastWestEnded(double, double) {}
void GeoStationKeeping::northSouth(double, bool, double) {}

void GeoStationKeeping::setEarth(double rotation, double j22, double lambda22)
{
    rotation_ = rotation;
    j22_ = j22;
    lambda22_ = lambda22;
    day_ = 2.0 * pi / rotation;
}

void GeoStationKeeping::Reset(uint64_t CurrentSimNanos)
{
    last_ = seconds(CurrentSimNanos);
    errors_.clear();
    start_.reset();
    left_ = 0.0;
    across_ = false;
    nodeBurn_.reset();
    lastFit_.reset();
    push({}, CurrentSimNanos);
}

/// The longitude error now and its drift: a line, a sine and a cosine of one
/// turn of the Earth through the last day.
std::optional<GeoStationKeeping::Fit> GeoStationKeeping::fit(double t) const
{
    if (!start_ || t - *start_ < day_) {
        return std::nullopt;
    }
    const auto count = static_cast<Eigen::Index>(errors_.size());
    Eigen::MatrixXd basis(count, 4);
    for (Eigen::Index i = 0; i < count; ++i) {
        const double ago = errors_.times()[i] - t; // [s]
        basis.row(i) << 1.0, ago, std::sin(rotation_ * ago), std::cos(rotation_ * ago);
    }
    const Eigen::Map<const Eigen::VectorXd> errors(errors_.values(), count);
    const Eigen::Vector4d found = basis.colPivHouseholderQr().solve(errors);
    return Fit{ t, found[0], found[1] };
}

/// The delta-V [m/s] along the velocity that brings the spacecraft back.
double GeoStationKeeping::planned(const Fit& fit, double semiMajorAxis, double longitude) const
{
    const double pull = 18.0 * std::pow(rotation_, 2.0) * j22_ * std::pow(rEquator / semiMajorAxis, 2.0)
                        * std::sin(2.0 * (longitude - lambda22_)); // [rad/s^2] of the Earth's triaxiality
    const double outward = std::copysign(1.0, fit.error);
    double wanted = 0.0; // [rad/s]
    if (pull * outward > 0.0) { // pushed further out: back over the whole box
        wanted = -outward * 2.0 * std::sqrt(std::abs(pull) * deadband);
    } else if (!(std::pow(fit.rate, 2.0) / (2.0 * std::max(std::abs(pull), 1e-30)) > driftStopFraction * deadband)) {
        return 0.0; // the pull turns it round soon enough
    }
    return -semiMajorAxis * (wanted - fit.rate) / 3.0;
}

/// The thrust [N] of a burn about a node, where the orbit crosses the equator.
Vector GeoStationKeeping::acrossOrbit(const Vector& r, const Vector& v, const Vector& normal, const Vector& pole,
                                      double inclination, double whole, double step)
{
    const Vector outward = over(r, norm(r));
    if (!nodeBurn_) {
        Vector node = cross(pole, normal);
        if (norm(node) < 1e-12 || !across_) {
            return {};
        }
        node = over(node, norm(node));
        node = times(node, std::copysign(1.0, dot(outward, node))); // the nearer one
        const double needed = norm(v) * (inclination - inclinationResetFraction * inclinationMax); // [m/s]
        const double meanMotion = std::sqrt(mu / std::pow(norm(r), 3.0));                          // [rad/s]
        const double halfArc = std::min(0.5 * needed * whole / thrustN * meanMotion, maxHalfArc);  // [rad]
        if (dot(outward, node) < std::cos(halfArc)) {
            return {}; // not there yet
        }
        const Vector tilt = minus(normal, times(pole, dot(normal, pole)));
        const double sign = -std::copysign(1.0, dot(cross(node, pole), tilt));
        nodeBurn_ = { node, halfArc, times(pole, sign), needed, 0.0 };
    }
    if (dot(outward, nodeBurn_->node) < std::cos(nodeBurn_->halfArc) || !across_) {
        if (nodeBurn_->done >= nsCompletionFraction * nodeBurn_->needed) {
            across_ = false;
        }
        nodeBurn_.reset();
        return {};
    }
    nodeBurn_->done += thrustN / whole * step;
    return times(nodeBurn_->direction, thrustN);
}

void GeoStationKeeping::keep(double t, double longitude, double smooth, double inclination, double along, double across)
{
    alongFired_ = alongFired_ || along > 0.0;
    acrossFired_ = acrossFired_ || across > 0.0;
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    record("lonLog", longitude);
    record("smoothLonLog", smooth);
    record("inclinationLog", inclination);
    record("ewBurnLog", alongFired_ ? 1.0 : 0.0);
    record("nsBurnLog", acrossFired_ ? 1.0 : 0.0);
    record("propellantLog", propellant);
    record("deltaVLog", cumulativeDeltaV);
    record("ewDeltaVLog", alongDv_);
    record("nsDeltaVLog", acrossDv_);
    alongFired_ = acrossFired_ = false;
}

void GeoStationKeeping::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload spacecraft = scStateInMsg();
    const Vector r = vector(spacecraft.r_BN_N); // [m]
    const Vector v = vector(spacecraft.v_BN_N); // [m/s]
    if (!(finite(r) && finite(v) && norm(v) > 0.0)) {
        keep(t, unknown, unknown, unknown, 0.0, 0.0);
        push({}, CurrentSimNanos);
        return;
    }
    const SpicePlanetStateMsgPayload earth = planetStateInMsg();
    const Matrix turned{ vector(earth.J20002Pfix[0]), vector(earth.J20002Pfix[1]), vector(earth.J20002Pfix[2]) };
    const Vector fixed = product(turned, r);
    const double longitude = std::atan2(fixed[1], fixed[0]); // [rad]
    double error = wrapped(longitude - targetLon);           // [rad]
    if (!errors_.empty()) { // no step at +-180 degrees
        error = errors_.newest() + wrapped(error - errors_.newest());
    }
    if (!start_) {
        start_ = t;
    }
    errors_.add(t, error, day_);

    const Vector pole = turned[2];
    const Vector momentum = cross(r, v);
    const Vector normal = over(momentum, norm(momentum));
    const double inclination = std::acos(std::clamp(dot(normal, pole), -1.0, 1.0)); // [rad]
    const double whole = mass();                                                    // [kg]
    std::optional<Fit> found;
    if (!lastFit_ || t - lastFit_->t >= fitIntervalS) {
        found = fit(t);
        lastFit_ = found;
    }
    const double smooth = lastFit_ ? lastFit_->error + lastFit_->rate * (t - lastFit_->t) : unknown;
    if (found && left_ == 0.0) {
        if (std::abs(found->error) > deadband && found->error * found->rate > 0.0) {
            left_ = planned(*found, semiMajorAxis(r, v, mu), longitude);
            const bool burns = left_ != 0.0;
            ewManeuvers += burns ? 1 : 0;
            if (debugRun && (burns || !saidNone_)) {
                saidNone_ = !burns;
                eastWestPlanned(t, found->error, found->rate, left_);
            }
        } else {
            saidNone_ = false;
        }
    }
    const bool before = across_;
    if (!across_ && inclination > inclinationMax) {
        across_ = true;
        ++nsManeuvers;
    } else if (across_ && inclination < inclinationResetFraction * inclinationMax) {
        across_ = false;
    }
    if (debugRun && across_ != before) {
        northSouth(t, across_, inclination);
    }

    double along = 0.0;  // [N]
    double across = 0.0; // [N]
    Vector force{};
    if ((left_ != 0.0 || across_ || nodeBurn_) && propellant <= 1e-9) {
        runDry(t);
    }
    if (propellant > 1e-9 && step > 0.0) {
        if (left_ != 0.0) {
            along = std::min(thrustN, std::abs(left_) * whole / step);
            force = plus(force, over(times(v, std::copysign(along, left_)), norm(v)));
            const double given = along / whole * step; // [m/s]
            if (given >= std::abs(left_) - 1e-12) {
                if (debugRun) {
                    eastWestEnded(t, given);
                }
                left_ = 0.0;
                errors_.clear(); // another drift: from the start
                start_.reset();
                lastFit_.reset();
            } else {
                left_ -= std::copysign(given, left_);
            }
        }
        if (across_ || nodeBurn_) {
            const Vector push = acrossOrbit(r, v, normal, pole, inclination, whole, step);
            across = norm(push);
            force = plus(force, push);
        }
    }
    if (norm(force) > 0.0) {
        cumulativeDeltaV += (along + across) / whole * step;
        alongDv_ += along / whole * step;
        acrossDv_ += across / whole * step;
    }
    burn(propellant, along + across, step);
    push(force, CurrentSimNanos);
    keep(t, longitude, targetLon + smooth, inclination, along, across);
}

void LibrationStationKeeping::plan(double, const std::vector<double>&, const std::vector<double>&) {}

void LibrationStationKeeping::startBurn(double size, const std::vector<double>& direction)
{
    left_ = size;
    std::copy_n(direction.begin(), 3, direction_.begin());
}

void LibrationStationKeeping::Reset(uint64_t CurrentSimNanos)
{
    last_ = seconds(CurrentSimNanos);
    next_ = *last_ + intervalS; // the start is on the orbit
    left_ = 0.0;
    push({}, CurrentSimNanos);
}

void LibrationStationKeeping::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double step = stepTo(t);
    const SCStatesMsgPayload spacecraft = scStateInMsg();
    const Vector r = vector(spacecraft.r_BN_N); // [m]
    const Vector v = vector(spacecraft.v_BN_N); // [m/s]
    if (t >= next_ - 1e-6 && left_ == 0.0 && finite(r) && finite(v)) {
        next_ += intervalS;
        plan(t, { r.begin(), r.end() }, { v.begin(), v.end() });
    }
    double thrust = 0.0; // [N]
    if (left_ > 0.0) {
        if (propellant <= 1e-9) {
            runDry(t);
            left_ = 0.0;
        } else if (step > 0.0) {
            const double whole = mass(); // [kg]
            thrust = std::min(thrustN, left_ * whole / step);
            const double given = thrust / whole * step; // [m/s]
            cumulativeDeltaV += given;
            left_ = given >= left_ - 1e-12 ? 0.0 : left_ - given;
        }
    }
    burn(propellant, thrust, step);
    push(times(direction_, thrust), CurrentSimNanos);
    burned_ = burned_ || thrust > 0.0;
    if (due(t)) {
        record("tLog", t);
        record("burnLog", burned_ ? 1.0 : 0.0);
        record("propellantLog", propellant);
        record("deltaVLog", cumulativeDeltaV);
        burned_ = false;
    }
}

void FiniteBurn::lighter(double) {}

void FiniteBurn::setSpacecraft(DynamicObject* spacecraft, HubEffector* hub)
{
    spacecraft_ = spacecraft;
    hub_ = hub;
}

std::vector<double> FiniteBurn::position() const
{
    const Vector r = stateOf(*spacecraft_, hub_->nameOfHubPosition);
    return { r.begin(), r.end() };
}

std::vector<double> FiniteBurn::velocity() const
{
    const Vector v = stateOf(*spacecraft_, hub_->nameOfHubVelocity);
    return { v.begin(), v.end() };
}

double FiniteBurn::massNow()
{
    const double total = mass(); // [kg] at the last step; 0 before the first one
    return total > 0.0 ? total - booked_ : hub_->mHub;
}

void FiniteBurn::ignite(double t, double deltaV, int frame, const std::vector<double>& direction, double step, double loss)
{
    left_ = deltaV;
    frame_ = frame;
    std::copy_n(direction.begin(), 3, direction_.begin());
    step_ = step;
    loss_ = loss;
    if (!recorded_ || *recorded_ < t) {
        keep(t, false, 0.0);
    }
    setStep(t);
}

/// The force of the step from now: it gives the step the delta-V of the rocket
/// equation, though the hub keeps the mass of the step's start.
void FiniteBurn::setStep(double t)
{
    const double whole = massNow(); // [kg]
    const double exhaust = g0 * ispS; // [m/s]
    const double rest = 1.0 - thrustN * step_ / (exhaust * whole);
    const double full = rest > 0.0 ? -exhaust * std::log(rest) : std::numeric_limits<double>::infinity(); // [m/s]
    stepDv_ = std::min(left_, full);
    stepKg_ = -whole * std::expm1(-stepDv_ / exhaust);
    begun_ = t;
    burning = true;
    Vector direction = direction_;
    if (frame_ != 0) { // its turn at the middle of the step
        Vector r = stateOf(*spacecraft_, hub_->nameOfHubPosition);
        Vector v = stateOf(*spacecraft_, hub_->nameOfHubVelocity);
        keplerShift(r, v, mu, 0.5 * step_);
        const Vector momentum = cross(r, v);
        const Vector normal = over(momentum, norm(momentum));
        const Vector first = frame_ == 1 ? over(v, norm(v)) : over(r, norm(r));
        const Vector second = frame_ == 1 ? normal : cross(normal, first);
        const Vector third = frame_ == 1 ? cross(first, normal) : normal;
        direction = plus(plus(times(first, direction_[0]), times(second, direction_[1])), times(third, direction_[2]));
    }
    push(times(direction, whole * stepDv_ / step_), static_cast<uint64_t>(std::llround(t * 1.0e9)));
}

void FiniteBurn::stop()
{
    burning = false;
    left_ = 0.0;
}

void FiniteBurn::keep(double t, bool on, double thrust)
{
    recorded_ = t;
    record("tLog", t);
    record("burnOnLog", on ? 1.0 : 0.0);
    record("thrustLog", thrust);
    record("deltaVLog", delta_v_m_s);
    record("propellantUsedLog", propellant_used_kg);
    record("gravityLossLog", gravity_loss_m_s);
}

void FiniteBurn::Reset(uint64_t CurrentSimNanos)
{
    stop();
    push({}, CurrentSimNanos);
}

void FiniteBurn::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    booked_ = 0.0;
    if (!burning) {
        if (due(t) || wasBurning_) {
            keep(t, false, 0.0);
        }
        wasBurning_ = false;
        return;
    }
    if (t <= begun_) { // the run's first step: nothing flown yet
        return;
    }
    delta_v_m_s += stepDv_;
    propellant_used_kg += stepKg_;
    hub_->mHub -= stepKg_;
    lighter(t);
    booked_ = stepKg_;
    left_ -= stepDv_;
    if (left_ > nothingLeft) {
        setStep(t);
    } else {
        stop();
        push({}, CurrentSimNanos);
        gravity_loss_m_s += loss_;
    }
    wasBurning_ = true;
    keep(t, true, thrustN);
}
