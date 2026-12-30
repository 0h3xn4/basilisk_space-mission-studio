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
#include "approach.h"

#include <algorithm>
#include <cmath>

using namespace sms::steps;

namespace {

// As in `engine/approach.py`.
constexpr double peakSpeed = 1.875;
const double peakAcceleration = 10.0 / std::sqrt(3.0);
constexpr double pathShare = 0.5;
constexpr double pi = 3.14159265358979323846;

bool isRecordTime(const std::vector<double>& times, double now, double interval)
{
    return times.empty() || now - times.back() >= interval - 1.0e-6;
}

} // namespace

void ApproachGuidance::setPort(const double axes[3][3], const double offset[3], const double joined[3][3])
{
    axes_ = { vector(axes[0]), vector(axes[1]), vector(axes[2]) };
    offset_ = vector(offset);
    joined_ = { vector(joined[0]), vector(joined[1]), vector(joined[2]) };
}

void ApproachGuidance::setApproach(double standoff, double transferSpeed, double hold, double closingSpeed,
                                   double frequency, double maxForce)
{
    standoff_ = standoff;
    transferSpeed_ = transferSpeed;
    hold_ = hold;
    closing_ = closingSpeed;
    frequency_ = frequency;
    maxForce_ = maxForce;
}

double ApproachGuidance::mass(uint64_t now)
{
    const double found = massInMsg.isWritten() ? massInMsg().massSC : 0.0;
    VehicleConfigMsgPayload payload{};
    payload.massSC = found > 0.0 ? found : 1.0; // [kg] the control asks for a mass before the first step
    configOutMsg.write(&payload, moduleID, now);
    return payload.massSC;
}

void ApproachGuidance::Reset(uint64_t CurrentSimNanos)
{
    way_.reset();
    times_.clear();
    errors_.clear();
    mass(CurrentSimNanos);
}

/// `approach.Path`: its times.
ApproachGuidance::Way ApproachGuidance::way(const Vector& place, const Vector& speed, double acceleration) const
{
    const double distance = norm(minus({ standoff_, 0.0, 0.0 }, place));
    const double transfer = std::max({ peakSpeed * distance / transferSpeed_,
                                       std::sqrt(peakAcceleration * distance / (pathShare * acceleration)),
                                       norm(speed) * 3.0 / (pathShare * acceleration) });
    return { place, speed, transfer, transfer + hold_,
             std::max(peakSpeed * closing_ / (pathShare * acceleration), 1.0 / (2.0 * pi * frequency_)) };
}

ApproachGuidance::Point ApproachGuidance::transfer(double t) const
{
    const double span = way_->transfer;
    const double x = t / span;
    const double x2 = std::pow(x, 2.0);
    const double x3 = std::pow(x, 3.0);
    const double x4 = std::pow(x, 4.0);
    const double x5 = std::pow(x, 5.0);
    const Vector goal{ standoff_, 0.0, 0.0 };
    Point point;
    for (int i = 0; i < 3; ++i) {
        const double way = goal[i] - way_->start[i];
        const double drift = way_->speed[i] * span;
        const double a = 10.0 * way - 6.0 * drift;
        const double b = -15.0 * way + 8.0 * drift;
        const double c = 6.0 * way - 3.0 * drift;
        point.place[i] = way_->start[i] + drift * x + a * x3 + b * x4 + c * x5;
        point.speed[i] = (drift + 3.0 * a * x2 + 4.0 * b * x3 + 5.0 * c * x4) / span;
        point.acceleration[i] = (6.0 * a * x + 12.0 * b * x2 + 20.0 * c * x3) / std::pow(span, 2.0);
    }
    return point;
}

ApproachGuidance::Point ApproachGuidance::at(double t) const
{
    if (t < way_->transfer) {
        return transfer(t);
    }
    const Vector goal{ standoff_, 0.0, 0.0 };
    if (t < way_->close) {
        return { goal, {}, {} };
    }
    const double since = t - way_->close;
    const double ramp = way_->ramp;
    double along = closing_ * (since - 0.5 * ramp);
    double speed = closing_;
    double acceleration = 0.0;
    if (since < ramp) { // the speed grows smoothly, and then stays
        const double x = since / ramp;
        along = closing_ * ramp * (std::pow(x, 3.0) - 0.5 * std::pow(x, 4.0));
        speed = closing_ * (3.0 * std::pow(x, 2.0) - 2.0 * std::pow(x, 3.0));
        acceleration = closing_ * 6.0 * (x - std::pow(x, 2.0)) / ramp;
    }
    if (along >= standoff_) { // at the port, where the ports should have joined
        return {};
    }
    const Vector axis{ -1.0, 0.0, 0.0 };
    return { plus(goal, times(axis, along)), times(axis, speed), times(axis, acceleration) };
}

void ApproachGuidance::UpdateState(uint64_t CurrentSimNanos)
{
    const double ownMass = mass(CurrentSimNanos);
    const SCStatesMsgPayload target = targetInMsg();
    const SCStatesMsgPayload own = ownInMsg();
    const Vector r1 = vector(target.r_BN_N), v1 = vector(target.v_BN_N), omega = vector(target.omega_BN_B);
    const Vector r2 = vector(own.r_BN_N), v2 = vector(own.v_BN_N);
    const Matrix dcm = mrpToMatrix(vector(target.sigma_BN));

    NavTransMsgPayload nav{};
    std::copy(r2.begin(), r2.end(), nav.r_BN_N);
    std::copy(v2.begin(), v2.end(), nav.v_BN_N);
    navOutMsg.write(&nav, moduleID, CurrentSimNanos);

    AttRefMsgPayload attitude{};
    const Vector sigma = matrixToMrp(product(joined_, dcm));
    const Vector rate = transposedProduct(dcm, omega);
    std::copy(sigma.begin(), sigma.end(), attitude.sigma_RN);
    std::copy(rate.begin(), rate.end(), attitude.omega_RN_N);
    attRefOutMsg.write(&attitude, moduleID, CurrentSimNanos);

    const double since = static_cast<double>(static_cast<int64_t>(CurrentSimNanos) - startNs) * 1.0e-9; // [s]
    TransRefMsgPayload reference{};
    double error = 0.0;
    if (since >= 0.0) {
        if (!way_) { // `approach.seen_from_port`
            const Vector apart = product(dcm, minus(r2, r1));
            const Vector moves = minus(product(dcm, minus(v2, v1)), cross(omega, apart));
            way_ = way(transposedProduct(axes_, minus(apart, offset_)), transposedProduct(axes_, moves),
                       maxForce_ / ownMass);
        }
        const Vector a1 = over(times(r1, -mu), std::pow(norm(r1), 3.0));
        const Point point = at(since); // `approach.reference`
        const Vector apart = plus(offset_, product(axes_, point.place));
        const Vector along = product(axes_, point.speed);
        const Vector change = product(axes_, point.acceleration);
        const Vector r = plus(r1, transposedProduct(dcm, apart));
        const Vector v = plus(v1, transposedProduct(dcm, plus(along, cross(omega, apart))));
        const Vector a = plus(a1, transposedProduct(dcm, plus(plus(change, times(cross(omega, along), 2.0)),
                                                              cross(omega, cross(omega, apart)))));
        std::copy(r.begin(), r.end(), reference.r_RN_N);
        std::copy(v.begin(), v.end(), reference.v_RN_N);
        std::copy(a.begin(), a.end(), reference.a_RN_N);
        error = norm(minus(r2, r));
    }
    const double now = static_cast<double>(CurrentSimNanos) * 1.0e-9; // [s]
    if (isRecordTime(times_, now, logInterval)) {
        times_.push_back(now);
        errors_.push_back(error);
    }
    refOutMsg.write(&reference, moduleID, CurrentSimNanos);
}

void ApproachThrust::Reset(uint64_t CurrentSimNanos)
{
    wasJoined_ = false;
    deltaV_ = held_ = 0.0;
    last_.reset();
    times_.clear();
    forces_.clear();
    deltaVs_.clear();
    CmdForceInertialMsgPayload force{};
    CmdTorqueBodyMsgPayload torque{};
    AttGuidMsgPayload guidance{};
    forceOutMsg.write(&force, moduleID, CurrentSimNanos);
    torqueOutMsg.write(&torque, moduleID, CurrentSimNanos);
    attGuidOutMsg.write(&guidance, moduleID, CurrentSimNanos);
}

void ApproachThrust::UpdateState(uint64_t CurrentSimNanos)
{
    const bool joined = joinedInMsg().deviceStatus != 0;
    wasJoined_ = wasJoined_ || joined;
    const bool flies = static_cast<int64_t>(CurrentSimNanos) >= startNs && !wasJoined_;
    const SCStatesMsgPayload state = ownInMsg();
    AttGuidMsgPayload guidance{};
    if (joined) { // no error at all: the attitude control lets go
        std::copy_n(state.omega_BN_B, 3, guidance.omega_RN_B);
    } else {
        guidance = flies ? dockGuidInMsg() : ownGuidInMsg();
    }
    attGuidOutMsg.write(&guidance, moduleID, CurrentSimNanos);

    Vector force{}; // [N]
    if (flies) {
        const CmdForceInertialMsgPayload asked = forceInMsg();
        force = vector(asked.forceRequestInertial);
    }
    double size = norm(force);
    if (size > maxForce) {
        force = times(force, maxForce / size);
        size = maxForce;
    }
    CmdForceInertialMsgPayload command{};
    std::copy(force.begin(), force.end(), command.forceRequestInertial);
    forceOutMsg.write(&command, moduleID, CurrentSimNanos);

    const SCMassPropsMsgPayload body = massInMsg();
    CmdTorqueBodyMsgPayload torque{}; // about the body's origin, so that the force acts at the center of mass
    const Vector about = cross(vector(body.c_B), product(mrpToMatrix(vector(state.sigma_BN)), force));
    std::copy(about.begin(), about.end(), torque.torqueRequestBody);
    torqueOutMsg.write(&torque, moduleID, CurrentSimNanos);
    keep(CurrentSimNanos, size, body.massSC);
}

void ApproachThrust::keep(uint64_t now, double size, double mass)
{
    deltaV_ += held_ * static_cast<double>(now - last_.value_or(now)) * 1.0e-9;
    const double seconds = static_cast<double>(now) * 1.0e-9;
    if (isRecordTime(times_, seconds, logInterval)) {
        times_.push_back(seconds);
        forces_.push_back(size);
        deltaVs_.push_back(deltaV_);
    }
    held_ = size / mass;
    last_ = now;
}
