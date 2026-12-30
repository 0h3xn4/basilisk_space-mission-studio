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
#include "attitudeModes.h"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

Vector unit(const Vector& v)
{
    const double size = norm(v);
    return size > 0.0 ? over(v, size) : v;
}

double trace(const Matrix& m)
{
    return m[0][0] + m[1][1] + m[2][2];
}

/// @brief The moment of inertia about a unit vector.
double about(const Matrix& inertia, const Vector& axis)
{
    return dot(transposedProduct(inertia, axis), axis);
}

/// @brief The mean of the two others.
double across(const Matrix& inertia, double axial)
{
    return std::max((trace(inertia) - axial) / 2.0, 1e-12);
}

double angleBetween(const Vector& a, const Vector& b)
{
    const Vector from = unit(a), to = unit(b);
    return std::atan2(norm(cross(from, to)), dot(from, to));
}

/// @brief The MRP of the smallest turn that takes direction a to b.
Vector turn(const Vector& a, const Vector& b)
{
    const Vector from = unit(a), to = unit(b);
    Vector axis = cross(from, to);
    const double sine = norm(axis);
    const double angle = std::atan2(sine, dot(from, to));
    if (sine < 1e-12) {
        if (angle < 1e-9) {
            return {};
        }
        axis = cross(from, { 1.0, 0.0, 0.0 });
        if (norm(axis) < 1e-6) {
            axis = cross(from, { 0.0, 1.0, 0.0 });
        }
    }
    return times(unit(axis), std::tan(angle / 4.0));
}

double nutation(const Vector& omega, const Matrix& inertia, const Vector& axis)
{
    const Vector momentum = product(inertia, omega);
    return norm(momentum) < 1e-12 ? 0.0 : angleBetween(axis, momentum);
}

/// @brief The rotation vector [rad] of a frame's turn.
Vector rotationVector(const Matrix& c)
{
    const double angle = std::acos(std::max(-1.0, std::min(1.0, (trace(c) - 1.0) / 2.0)));
    const Vector v{ c[1][2] - c[2][1], c[2][0] - c[0][2], c[0][1] - c[1][0] };
    const double size = norm(v);
    return size < 1e-12 ? Vector{} : times(over(v, size), angle);
}

AttGuidMsgPayload guidance(const Vector& sigma, const Vector& error, const Vector& reference)
{
    AttGuidMsgPayload out{};
    std::copy(sigma.begin(), sigma.end(), out.sigma_BR);
    std::copy(error.begin(), error.end(), out.omega_BR_B);
    std::copy(reference.begin(), reference.end(), out.omega_RN_B);
    return out;
}

CmdTorqueBodyMsgPayload command(const Vector& torque)
{
    CmdTorqueBodyMsgPayload out{};
    std::copy(torque.begin(), torque.end(), out.torqueRequestBody);
    return out;
}

MTBCmdMsgPayload rodCommand(const std::vector<double>& dipoles)
{
    MTBCmdMsgPayload out{};
    std::copy_n(dipoles.begin(), std::min<std::size_t>(dipoles.size(), std::size(out.mtbDipoleCmds)), out.mtbDipoleCmds);
    return out;
}

} // namespace

void TorqueRods::set(const std::vector<double>& axes, const std::vector<double>& split,
                     const std::vector<double>& largest)
{
    axes_.clear();
    split_.clear();
    for (std::size_t rod = 0; rod < largest.size(); ++rod) {
        axes_.push_back({ axes.at(3 * rod), axes.at(3 * rod + 1), axes.at(3 * rod + 2) });
        split_.push_back({ split.at(3 * rod), split.at(3 * rod + 1), split.at(3 * rod + 2) });
    }
    largest_ = largest;
}

std::vector<double> TorqueRods::dipoles(const Vector& body) const
{
    std::vector<double> out;
    double ratio = 0.0; // [-] of the largest dipole
    for (std::size_t rod = 0; rod < split_.size(); ++rod) {
        out.push_back(dot(split_[rod], body));
        ratio = std::max(ratio, std::abs(out.back()) / largest_[rod]);
    }
    if (ratio > 1.0) {
        for (double& dipole : out) {
            dipole /= ratio;
        }
    }
    return out;
}

Vector TorqueRods::body(const std::vector<double>& dipoles) const
{
    Vector out{};
    for (std::size_t rod = 0; rod < axes_.size(); ++rod) {
        for (int i = 0; i < 3; ++i) {
            out[i] = std::fma(axes_[rod][i], dipoles[rod], out[i]);
        }
    }
    return out;
}

void SpinStabilised::setBody(const std::vector<double>& inertia, const std::vector<double>& axis,
                             const std::vector<double>& target)
{
    inertia_ = matrixFromPython(inertia);
    axis_ = fromPython(axis);
    target_ = fromPython(target);
}

void SpinStabilised::Reset(uint64_t CurrentSimNanos)
{
    startLogs();
    send(attGuidOutMsg, guidance({}, {}, {}), CurrentSimNanos);
    send(cmdTorqueOutMsg, command({}), CurrentSimNanos);
}

Vector SpinStabilised::torque(const Vector& omega, const std::optional<Vector>& target) const
{
    const Vector a = unit(axis_);
    const double axial = about(inertia_, a);
    const double rate = dot(omega, a);
    Vector out = times(a, -(axial / spinTimeS) * (rate - spinRateRadS));
    out = minus(out, times(minus(omega, times(a, rate)), across(inertia_, axial) / nutationTimeS));
    const Vector momentum = product(inertia_, omega);
    const double size = norm(momentum);
    if (size > 1e-12 && target) {
        const Vector along = over(momentum, size);
        const Vector d = unit(*target);
        Vector push = minus(d, times(along, dot(d, along)));
        if (norm(push) < 1e-9 && dot(d, along) < 0.0) { // exactly opposite: any side
            push = unit(std::abs(along[0]) < 0.9 ? cross(along, { 1.0, 0.0, 0.0 }) : cross(along, { 0.0, 1.0, 0.0 }));
        }
        out = plus(out, times(push, size / precessionTimeS));
    }
    const double total = norm(out);
    return maxTorque > 0.0 && total > maxTorque ? times(out, maxTorque / total) : out;
}

void SpinStabilised::UpdateState(uint64_t CurrentSimNanos)
{
    const NavAttMsgPayload nav = navAttInMsg();
    const Vector omega = vector(nav.omega_BN_B);
    std::optional<Vector> target;
    if (!useSun) {
        target = product(mrpToMatrix(vector(nav.sigma_BN)), target_);
    } else if (const Vector sun = vector(nav.vehSunPntBdy); norm(sun) > 0.0) {
        target = sun;
    }
    const double rate = dot(omega, axis_);
    const Vector sigma = target ? turn(*target, axis_) : Vector{};
    const Vector error = plus(minus(omega, times(axis_, rate)), times(axis_, rate - spinRateRadS));
    send(attGuidOutMsg, guidance(sigma, error, {}), CurrentSimNanos);
    send(cmdTorqueOutMsg, command(torque(omega, target)), CurrentSimNanos);
    if (const double t = seconds(CurrentSimNanos); due(t)) {
        record("tLog", t);
        record("rateLog", rate);
        record("axisErrorLog", target ? angleBetween(axis_, *target) : std::numeric_limits<double>::quiet_NaN());
        record("nutationLog", nutation(omega, inertia_, axis_));
    }
}

void MomentumBias::setBody(const std::vector<double>& inertia, const std::vector<double>& wheel,
                           const std::vector<double>& nadir)
{
    inertia_ = matrixFromPython(inertia);
    wheel_ = fromPython(wheel);
    nadir_ = fromPython(nadir);
}

void MomentumBias::Reset(uint64_t CurrentSimNanos)
{
    startLogs();
    send(attGuidOutMsg, guidance({}, {}, {}), CurrentSimNanos);
    send(cmdTorqueOutMsg, command({}), CurrentSimNanos);
    send(rwMotorTorqueOutMsg, ArrayMotorTorqueMsgPayload{}, CurrentSimNanos);
    send(mtbCmdOutMsg, MTBCmdMsgPayload{}, CurrentSimNanos);
}

Vector MomentumBias::rollYawTorque(const Vector& theta, const Vector& rate, double excess) const
{
    const double sign = biasSpeed >= 0.0 ? 1.0 : -1.0;
    const Vector g = unit(times(wheel_, sign));
    const double inertia = across(inertia_, about(inertia_, g));
    const Vector acrossRate = minus(rate, times(g, dot(rate, g)));
    // The momentum points along g; a tilt theta moves it by theta x g, so it is pushed back.
    Vector out = times(cross(theta, g), -(std::abs(wheelInertia * biasSpeed) / rollYawTimeS));
    out = minus(out, times(acrossRate, 2.0 * inertia / nutationTimeS));
    return minus(out, times(g, excess / wheelTimeS));
}

void MomentumBias::UpdateState(uint64_t CurrentSimNanos)
{
    const NavAttMsgPayload att = navAttInMsg();
    const NavTransMsgPayload trans = navTransInMsg();
    const double sign = biasSpeed >= 0.0 ? 1.0 : -1.0;
    const Vector pitch = times(wheel_, sign); // the direction of the wheel's momentum
    const Matrix bodyFromInertial = mrpToMatrix(vector(att.sigma_BN));
    const Vector r = vector(trans.r_BN_N), v = vector(trans.v_BN_N);

    // The reference's axes: down, along the orbit and against its normal, in the inertial and the body frame.
    const Vector momentum = cross(r, v), normal = unit(momentum);
    const Vector down = times(unit(r), -1.0), against = times(normal, -1.0);
    const Matrix inInertial{ down, cross(against, down), against };
    const Vector g = unit(pitch), ahead = unit(minus(nadir_, times(g, dot(nadir_, g))));
    const Matrix inBody{ ahead, cross(g, ahead), g };
    const Matrix reference = product(transposed(inBody), inInertial);
    const Matrix error = product(bodyFromInertial, transposed(reference));
    const Vector theta = rotationVector(error); // [rad]
    const Vector turning = product(bodyFromInertial, times(normal, norm(momentum) / dot(r, r)));
    const Vector rate = minus(vector(att.omega_BN_B), turning);

    const double w = 1.0 / pitchTimeS;
    const double axial = about(inertia_, g);
    const double torque = sign * (axial * w * w * dot(theta, g) + 2.0 * damping * axial * w * dot(rate, g)); // [N*m]
    ArrayMotorTorqueMsgPayload wheel{};
    wheel.motorTorque[0] = torque;
    send(rwMotorTorqueOutMsg, wheel, CurrentSimNanos);
    Vector onBody = times(wheel_, -torque);
    if (!rods.empty() && magInMsg.isLinked()) {
        const double speed = rwSpeedsInMsg.isLinked() ? rwSpeedsInMsg().wheelSpeeds[0] : biasSpeed;
        const Vector wanted = rollYawTorque(theta, rate, wheelInertia * (speed - biasSpeed) * sign);
        const Vector field = product(bodyFromInertial, vector(magInMsg().magField_N));
        const double square = dot(field, field);
        const std::vector<double> dipoles = square <= 0.0 ? std::vector<double>(rods.size(), 0.0)
                                                          : rods.dipoles(over(cross(field, wanted), square));
        send(mtbCmdOutMsg, rodCommand(dipoles), CurrentSimNanos);
        onBody = plus(onBody, cross(rods.body(dipoles), field));
    }
    send(attGuidOutMsg, guidance(matrixToMrp(error), rate, turning), CurrentSimNanos);
    send(cmdTorqueOutMsg, command(onBody), CurrentSimNanos);
    if (const double t = seconds(CurrentSimNanos); due(t)) {
        const double along = dot(theta, pitch);
        record("tLog", t);
        record("pitchLog", along);
        record("rollYawLog", norm(minus(theta, times(pitch, along))));
    }
}

void DetumbleLaw::Reset(uint64_t CurrentSimNanos)
{
    active = true;
    endedAt = -1.0;
    last_.reset();
    calmSince_.reset();
    send(mtbCmdOutMsg, MTBCmdMsgPayload{}, CurrentSimNanos);
    send(rwMotorTorqueOutMsg, ArrayMotorTorqueMsgPayload{}, CurrentSimNanos);
}

Vector DetumbleLaw::dipole(double t, const Vector& field, double rate)
{
    const std::optional<double> last = last_;
    const Vector before = field_;
    last_ = t;
    field_ = field;
    if (!active) {
        return {};
    }
    if (rate < untilRate) {
        calmSince_ = calmSince_.value_or(t);
        if (t - *calmSince_ >= holdS - 1e-9) {
            active = false;
            endedAt = t;
            return {};
        }
    } else {
        calmSince_.reset();
    }
    const double square = dot(field, field);
    if (!last || t <= *last || square <= 0.0) {
        return {};
    }
    return times(over(minus(field, before), t - *last), -(gain / square));
}

void DetumbleLaw::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const double rate = norm(vector(navAttInMsg().omega_BN_B)); // [rad/s]
    const Vector wanted = dipole(t, vector(tamInMsg().tam_B), rate);
    MTBCmdMsgPayload forRods{};
    ArrayMotorTorqueMsgPayload forWheels{}; // zeros while the detumble runs
    if (active) {
        forRods = rodCommand(rods.dipoles(wanted));
    } else {
        if (mtbPassInMsg.isLinked() && mtbPassInMsg.isWritten()) {
            forRods = mtbPassInMsg();
        }
        if (rwMotorTorqueInMsg.isLinked() && rwMotorTorqueInMsg.isWritten()) {
            forWheels = rwMotorTorqueInMsg();
        }
    }
    send(mtbCmdOutMsg, forRods, CurrentSimNanos);
    send(rwMotorTorqueOutMsg, forWheels, CurrentSimNanos);
    if (due(t)) {
        record("tLog", t);
        record("activeLog", active ? 1.0 : 0.0);
        record("rateLog", rate);
        record("dipoleLog", norm(wanted));
    }
}
