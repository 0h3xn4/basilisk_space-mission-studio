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

#include "arrayDrive.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

constexpr double pi = 3.14159265358979323846;

double sum(const Vector& a, const Vector& b)
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

/// @brief `array_drive.sun_in_body`: plain sums, unlike `mrpToMatrix`.
Vector inBody(const Vector& sigma, const Vector& v)
{
    const double square = sum(sigma, sigma);
    const double scale = 1.0 / ((1.0 + square) * (1.0 + square));
    const Vector c = cross(sigma, v);
    const Vector d = cross(sigma, c);
    const double twice = 8.0 * scale;
    const double once = 4.0 * (1.0 - square) * scale;
    return { v[0] + twice * d[0] - once * c[0], v[1] + twice * d[1] - once * c[1], v[2] + twice * d[2] - once * c[2] };
}

double wrap(double angle)
{
    const double wrapped = std::remainder(angle, 2.0 * pi);
    return wrapped == -pi ? pi : wrapped;
}

double within(double value, double limit)
{
    return std::min(limit, std::max(-limit, value));
}

/// @brief `array_drive.stopped_target`: the goal between the stops, and whether it is the target itself.
std::pair<double, bool> betweenStops(double target, double angle, double low, double high)
{
    std::optional<double> nearest;
    for (double turn = target + 2.0 * pi * std::ceil((low - target) / (2.0 * pi)); turn <= high + 1e-12;
         turn += 2.0 * pi) {
        if (!nearest || std::abs(turn - angle) < std::abs(*nearest - angle)) {
            nearest = turn;
        }
    }
    if (nearest) {
        return { *nearest, true };
    }
    return { std::abs(wrap(target - low)) <= std::abs(wrap(target - high)) ? low : high, false };
}

} // namespace

void SolarArrayDrive::setAxes(const std::vector<double>& axis, const std::vector<double>& normal)
{
    axis_ = { axis.at(0), axis.at(1), axis.at(2) };
    normal_ = { normal.at(0), normal.at(1), normal.at(2) };
    side_ = cross(axis_, normal_);
}

void SolarArrayDrive::setStops(double low, double high)
{
    stops_ = { low, high };
}

void SolarArrayDrive::setRules(double gain, double alongAxis)
{
    gain_ = gain;
    alongAxis_ = alongAxis;
}

void SolarArrayDrive::Reset(uint64_t CurrentSimNanos)
{
    last_.reset();
    lastTarget_.reset();
    elevation_ = elevationInitRad;
    elevationRate_ = 0.0;
    HingedRigidBodyMsgPayload out{};
    refOutMsg.write(&out, moduleID, CurrentSimNanos);
    out.theta = elevation_;
    elevationRefOutMsg.write(&out, moduleID, CurrentSimNanos);
}

/// `array_drive.sun_angle_target`
std::optional<double> SolarArrayDrive::sunAngle(const Vector& sun) const
{
    const double along = sum(axis_, sun);
    if (std::abs(along) >= std::cos(alongAxis_) * std::sqrt(sum(sun, sun))) {
        return std::nullopt;
    }
    const Vector square = minus(sun, times(axis_, along)); // the part square to the axis
    return std::atan2(sum(axis_, cross(normal_, square)), sum(normal_, square));
}

/// The rate `rate` and a gain on the angle `left` to go, within the drive's limit.
double SolarArrayDrive::command(double rate, double left, double step) const
{
    const double gain = step <= 0.0 ? gain_ : std::min(gain_, 0.5 / step);
    return within(rate + gain * left, maxRateRadS);
}

void SolarArrayDrive::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = static_cast<double>(CurrentSimNanos) * 1.0e-9; // [s]
    const SCStatesMsgPayload state = scStateInMsg();
    const Vector away = minus(vector(sunInMsg().PositionVector), vector(state.r_BN_N)); // [m]
    const Vector sun = inBody(vector(state.sigma_BN), away);
    const std::optional<double> target = sunAngle(sun);
    const double step = last_ ? t - *last_ : 0.0;
    HingedRigidBodyMsgPayload out{};
    out.theta = angleInMsg().theta; // the angle is not held, only the rate
    double goal = out.theta;        // [rad]
    if (target) {
        const double rate = lastTarget_ && step > 0.0 ? wrap(*target - *lastTarget_) / step : 0.0; // [rad/s]
        if (stops_) {
            const auto [stop, reachable] = betweenStops(*target, out.theta, (*stops_)[0], (*stops_)[1]);
            goal = stop;
            out.thetaDot = command(reachable ? rate : 0.0, goal - out.theta, step);
        } else {
            goal = *target;
            out.thetaDot = command(rate, wrap(goal - out.theta), step);
        }
    }
    last_ = t;
    lastTarget_ = target;
    refOutMsg.write(&out, moduleID, CurrentSimNanos);
    if (twoAxis) {
        tip(sun, goal, step, CurrentSimNanos);
    }
    if (thinner_.due(t, logInterval)) {
        const SCStatesMsgPayload panel = panelStateInMsg();
        const double cosine = inBody(vector(panel.sigma_BN), away)[2] / hypot(away);
        times_.push_back(t);
        targets_.push_back(target.value_or(std::numeric_limits<double>::quiet_NaN()));
        commands_.push_back(out.thetaDot);
        angles_.push_back(std::acos(std::min(1.0, std::max(-1.0, cosine))));
    }
}

/// The second axis: its reference moves on at the last rate, then takes a new one to `array_drive.elevation_target`.
void SolarArrayDrive::tip(const Vector& sun, double drive, double step, uint64_t nanos)
{
    elevation_ += elevationRate_ * step;
    const Vector s = over(sun, norm(sun));
    const Vector turned = plus(times(normal_, std::cos(drive)), times(side_, std::sin(drive)));
    const double goal = within(std::atan2(-dot(s, axis_), dot(s, turned)), elevationLimitRad);
    elevationRate_ = command(0.0, goal - elevation_, step);
    HingedRigidBodyMsgPayload out{};
    out.theta = elevation_;
    out.thetaDot = elevationRate_;
    elevationRefOutMsg.write(&out, moduleID, nanos);
}
