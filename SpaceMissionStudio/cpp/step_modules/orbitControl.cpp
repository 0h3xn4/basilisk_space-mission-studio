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
#include "orbitControl.h"

#include <algorithm>
#include <cmath>

using namespace sms::steps;

namespace {

double length(const std::array<double, 2>& a)
{
    return std::sqrt(std::fma(a[1], a[1], 0.0 + a[0] * a[0]));
}

std::array<double, 2> eccentricityStep(const OnTimeThruster::Order& order, double deltaV)
{
    const double size = order.sign * 2.0 * deltaV / order.speed;
    return { size * std::cos(order.latitude), size * std::sin(order.latitude) };
}

} // namespace

void OnTimeThruster::reset()
{
    pulseLeftS = 0.0;
    owner_ = maneuver_ = nullptr;
    eccentricity_ = {};
}

bool OnTimeThruster::startAllowed(const Order& order, double onTime) const
{
    if (!eccentricityNeutral) {
        return true;
    }
    const double acceleration = order.thrust / order.mass; // [m/s^2]
    const double tolerance = std::max(4.0 * acceleration / (order.speed * order.meanMotion),
                                      gateFactor * 2.0 * acceleration * onTime / order.speed);
    const auto step = eccentricityStep(order, acceleration * onTime);
    return length({ eccentricity_[0] + step[0], eccentricity_[1] + step[1] }) <= std::max(length(eccentricity_), tolerance);
}

OnTimeThruster::Firing OnTimeThruster::fire(const Order& order)
{
    if (pulseLeftS > 0.0 && owner_ != order.owner) {
        return {}; // busy with another controller's firing
    }
    if (!order.inSun || order.step <= 0.0) {
        pulseLeftS = 0.0;
        return {};
    }
    if (maneuver_ != order.owner) {
        eccentricity_ = {};
        maneuver_ = order.owner;
    }
    Firing firing;
    if (pulseLeftS <= 0.0) {
        if (!order.wanted) {
            return {};
        }
        const double piece = std::max(minOnTimeS, order.step); // [s]
        double onTime = piece;                                 // [s]
        if (order.deltaV) {
            onTime = *order.deltaV * order.mass / order.thrust;
            if (onTime <= 0.0) {
                return { 0.0, 0.0, true };
            }
            if (minOnTimeS > 0.0 && onTime < minOnTimeS) {
                if (onTime < skipFraction * minOnTimeS) {
                    return { 0.0, 0.0, true };
                }
                firing.extra = (minOnTimeS - onTime) * order.thrust / order.mass;
                onTime = minOnTimeS;
            }
            if (eccentricityNeutral && onTime >= piece + minOnTimeS) {
                onTime = piece; // the rest in pieces that the gate sees, none of them too short
            }
        }
        if (!startAllowed(order, onTime)) {
            return {};
        }
        pulseLeftS = onTime;
        owner_ = order.owner;
    }
    const double on = std::min(order.step, pulseLeftS); // [s]
    pulseLeftS -= on;
    firing.thrust = order.thrust * on / order.step;
    const auto step = eccentricityStep(order, order.thrust * on / order.mass);
    eccentricity_ = { eccentricity_[0] + step[0], eccentricity_[1] + step[1] };
    return firing;
}

void OrbitController::lightChanged(double, double, bool) {}
void OrbitController::depleted(double) {}

std::vector<double> OrbitController::log(const std::string& name) const
{
    const auto found = logs_.find(name);
    return found == logs_.end() ? std::vector<double>{} : found->second;
}

double OrbitController::stepTo(double t)
{
    const double step = last_ ? t - *last_ : 0.0;
    last_ = t;
    return step;
}

bool OrbitController::lit(double t)
{
    if (!eclipseInMsg.isLinked()) {
        return true;
    }
    light_ = eclipseInMsg().illuminationFactor;
    const bool now = *light_ > sunlitThreshold;
    if (now != wasLit_) {
        lightChanged(t, *light_, now);
        wasLit_ = now;
    }
    return now;
}

void OrbitController::burn(double& tank, double thrust, double step)
{
    if (thrust <= 0.0 || tank <= 1e-9) {
        return;
    }
    const double burned = std::min(thrust / (ispS * g0) * step, tank); // [kg]
    tank -= burned;
    if (hub_ != nullptr) {
        hub_->mHub -= burned;
    }
}

void OrbitController::push(const Vector& force, uint64_t now)
{
    CmdForceInertialMsgPayload payload = forceOutMsg.zeroMsgPayload;
    std::copy(force.begin(), force.end(), payload.forceRequestInertial);
    forceOutMsg.write(&payload, moduleID, now);
}

void OrbitController::runDry(double t)
{
    if (!dry_) {
        dry_ = true;
        depleted(t);
    }
}

namespace sms::steps {

double pairwiseSum(const double* values, std::size_t count)
{
    if (count < 8) {
        double sum = -0.0;
        for (std::size_t i = 0; i < count; ++i) {
            sum += values[i];
        }
        return sum;
    }
    if (count > 128) {
        std::size_t half = count / 2;
        half -= half % 8;
        return pairwiseSum(values, half) + pairwiseSum(values + half, count - half);
    }
    std::array<double, 8> r;
    std::copy(values, values + 8, r.begin());
    std::size_t i = 8;
    for (; i < count - count % 8; i += 8) {
        for (std::size_t k = 0; k < 8; ++k) {
            r[k] += values[i + k];
        }
    }
    double sum = ((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]));
    for (; i < count; ++i) {
        sum += values[i];
    }
    return sum;
}

double modulo(double a, double b)
{
    // std::fmod by std::remainder: the first one ties the library to a new version of the C library.
    double rest = std::remainder(std::abs(a), b); // exact
    if (rest < 0.0) {
        rest += b; // exact, as the remainder of a division is
    }
    if (a < 0.0 && rest != 0.0) {
        rest = b - rest;
    }
    return rest;
}

double floorDivided(double a, double b)
{
    const double quotient = (a - modulo(a, b)) / b;
    const double whole = std::floor(quotient);
    return quotient - whole > 0.5 ? whole + 1.0 : whole;
}

double wrapped(double angle)
{
    return modulo(angle + pi, 2.0 * pi) - pi;
}

bool finite(const Vector& v)
{
    return std::isfinite(v[0]) && std::isfinite(v[1]) && std::isfinite(v[2]);
}

double argumentOfLatitude(const Vector& r, const Vector& v)
{
    const Vector outward = over(r, norm(r));
    const Vector momentum = cross(r, v);
    const Vector normal = over(momentum, norm(momentum));
    const Vector toNode = cross({ 0.0, 0.0, 1.0 }, normal);
    const double size = norm(toNode);
    const Vector node = size > 1e-9 ? over(toNode, size) : Vector{ 1.0, 0.0, 0.0 };
    return std::atan2(dot(outward, cross(normal, node)), dot(outward, node));
}

double semiMajorAxis(const Vector& r, const Vector& v, double mu)
{
    return 1.0 / (2.0 / norm(r) - dot(v, v) / mu);
}

void Window::add(double t, double value, double length)
{
    times_.push_back(t);
    values_.push_back(value);
    while (!empty() && t - times_[first_] > length) {
        ++first_;
    }
    if (first_ > 1024 && first_ > size()) { // the memory of those that have left
        times_.erase(times_.begin(), times_.begin() + static_cast<std::ptrdiff_t>(first_));
        values_.erase(values_.begin(), values_.begin() + static_cast<std::ptrdiff_t>(first_));
        first_ = 0;
    }
}

double Window::circularMean() const
{
    std::vector<double> sines(size()), cosines(size());
    for (std::size_t i = 0; i < size(); ++i) {
        sines[i] = std::sin(values()[i]);
        cosines[i] = std::cos(values()[i]);
    }
    const double count = static_cast<double>(size());
    return std::atan2(pairwiseSum(sines.data(), size()) / count, pairwiseSum(cosines.data(), size()) / count);
}

} // namespace sms::steps
