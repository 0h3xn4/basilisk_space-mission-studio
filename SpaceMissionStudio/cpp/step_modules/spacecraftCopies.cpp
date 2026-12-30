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

#include "spacecraftCopies.h"

#include "products.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <utility>

namespace {

using sms::steps::Vector;

Vector read(const double (&from)[3])
{
    return { from[0], from[1], from[2] };
}

/// `mid_step._stumpff`: Stumpff's C(z) and S(z).
std::pair<double, double> stumpff(double z)
{
    if (z > 1e-6) {
        const double root = std::sqrt(z);
        return { (1.0 - std::cos(root)) / z, (root - std::sin(root)) / std::pow(root, 3.0) };
    }
    if (z < -1e-6) {
        const double root = std::sqrt(-z);
        return { (std::cosh(root) - 1.0) / -z, (std::sinh(root) - root) / std::pow(root, 3.0) };
    }
    return { 0.5 - z / 24.0 + z * z / 720.0, 1.0 / 6.0 - z / 120.0 + z * z / 5040.0 };
}

/// `mid_step.kepler_shift`: moves position and velocity `dt` seconds along the
/// two-body orbit, with the universal anomaly (H. D. Curtis, Orbital Mechanics
/// for Engineering Students, Algorithms 3.3 and 3.4).
void keplerShift(Vector& position, Vector& velocity, double mu, double dt)
{
    const double r0 = sms::steps::norm(position); // [m]
    if (dt == 0.0 || r0 == 0.0 || mu <= 0.0) {
        return;
    }
    const double rootMu = std::sqrt(mu);
    const double radial = sms::steps::dot(position, velocity) / r0;               // [m/s]
    const double alpha = 2.0 / r0 - sms::steps::dot(velocity, velocity) / mu;     // [1/m]
    double chi = alpha != 0.0 ? rootMu * std::abs(alpha) * dt : rootMu * dt / r0; // [m^0.5]
    for (int i = 0; i < 50; ++i) {
        const double z = alpha * chi * chi;
        const auto [c, s] = stumpff(z);
        const double f = r0 * radial / rootMu * chi * chi * c + (1.0 - alpha * r0) * std::pow(chi, 3.0) * s + r0 * chi
                         - rootMu * dt;
        const double slope = r0 * radial / rootMu * chi * (1.0 - z * s) + (1.0 - alpha * r0) * chi * chi * c + r0;
        const double step = f / slope;
        chi -= step;
        if (std::abs(step) <= 1e-12 * std::max(1.0, std::abs(chi))) {
            break;
        }
    }
    const double z = alpha * chi * chi;
    const auto [c, s] = stumpff(z);
    const double f = 1.0 - chi * chi / r0 * c;
    const double g = dt - std::pow(chi, 3.0) / rootMu * s; // [s]
    Vector moved;
    for (int i = 0; i < 3; ++i) {
        moved[i] = f * position[i] + g * velocity[i];
    }
    const double r1 = sms::steps::norm(moved);
    const double fRate = rootMu / (r1 * r0) * (alpha * std::pow(chi, 3.0) * s - chi); // [1/s]
    const double gRate = 1.0 - chi * chi / r1 * c;
    for (int i = 0; i < 3; ++i) {
        velocity[i] = fRate * position[i] + gRate * velocity[i];
    }
    position = moved;
}

struct Geodetic {
    double latitude, longitude; // [rad]
    double altitude;            // [m]
};

/// `geodesy.pcpf_to_geodetic` on the WGS-84 ellipsoid.
Geodetic geodetic(const Vector& r)
{
    constexpr double kRadius = 6378137.0; // [m] WGS-84 semi-major axis
    constexpr double kFlattening = 1.0 / 298.257223563;
    constexpr double kE2 = kFlattening * (2.0 - kFlattening);
    const double p = sms::steps::hypot(r[0], r[1]);
    double latitude = std::atan2(r[2], p * (1.0 - kE2));
    const auto altitudeAt = [&](double at, double sine, double n) {
        return std::abs(at) < std::numbers::pi / 4 ? p / std::cos(at) - n : r[2] / sine - n * (1.0 - kE2);
    };
    for (int i = 0; i < 50; ++i) {
        const double sine = std::sin(latitude);
        const double n = kRadius / std::sqrt(1.0 - kE2 * sine * sine);
        const double altitude = altitudeAt(latitude, sine, n);
        const double next = std::atan2(r[2], p * (1.0 - kE2 * n / (n + altitude)));
        const bool converged = std::abs(next - latitude) < 1e-13;
        latitude = next;
        if (converged) {
            break;
        }
    }
    const double sine = std::sin(latitude);
    const double n = kRadius / std::sqrt(1.0 - kE2 * sine * sine);
    return { latitude, std::atan2(r[1], r[0]), altitudeAt(latitude, sine, n) };
}

} // namespace

void MidStepState::Reset(uint64_t CurrentSimNanos)
{
    if (scStateInMsg.isWritten()) {
        UpdateState(CurrentSimNanos);
    }
}

void MidStepState::UpdateState(uint64_t CurrentSimNanos)
{
    SCStatesMsgPayload state = scStateInMsg();
    std::fill_n(state.TotalAccumDV_CN_N, 3, 0.0); // the Python module never copied it, and no reader takes it here
    Vector position = read(state.r_BN_N);
    Vector velocity = read(state.v_BN_N);
    keplerShift(position, velocity, mu_m3_s2, CurrentSimNanos > 0 || shift_at_start ? shift_s : 0.0);
    std::copy_n(position.begin(), 3, state.r_BN_N);
    std::copy_n(velocity.begin(), 3, state.v_BN_N);
    scStateOutMsg.write(&state, moduleID, CurrentSimNanos);
}

void GeodeticProxy::Reset(uint64_t CurrentSimNanos)
{
    if (scStateInMsg.isWritten() && planetInMsg.isWritten()) {
        UpdateState(CurrentSimNanos);
    }
}

void GeodeticProxy::UpdateState(uint64_t CurrentSimNanos)
{
    const SCStatesMsgPayload state = scStateInMsg();
    const SpicePlanetStateMsgPayload planet = planetInMsg();
    sms::steps::Matrix toFixed = {};
    bool oriented = false;
    Vector fromPlanet;
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) {
            toFixed[i][j] = planet.J20002Pfix[i][j];
            oriented = oriented || toFixed[i][j] != 0.0;
        }
        fromPlanet[i] = state.r_BN_N[i] - planet.PositionVector[i];
    }
    if (!oriented) {
        toFixed = { { { 1.0, 0.0, 0.0 }, { 0.0, 1.0, 0.0 }, { 0.0, 0.0, 1.0 } } };
    }
    const Geodetic at = geodetic(sms::steps::product(toFixed, fromPlanet));
    const double radius = sphere_radius_m + at.altitude; // [m]
    const Vector fixed = { radius * (std::cos(at.latitude) * std::cos(at.longitude)),
                           radius * (std::cos(at.latitude) * std::sin(at.longitude)),
                           radius * std::sin(at.latitude) };
    const Vector proxy = sms::steps::transposedProduct(toFixed, fixed);
    SCStatesMsgPayload out = scStateOutMsg.zeroMsgPayload;
    for (int i = 0; i < 3; ++i) {
        out.r_BN_N[i] = planet.PositionVector[i] + proxy[i];
        out.v_BN_N[i] = state.v_BN_N[i];
        out.sigma_BN[i] = state.sigma_BN[i];
    }
    scStateOutMsg.write(&out, moduleID, CurrentSimNanos);
}
