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
/// The motion on an orbit about one body, as `engine/mid_step.py` makes it.

#pragma once

#include "products.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace sms::steps {

/// `mid_step._stumpff`: Stumpff's C(z) and S(z).
inline std::pair<double, double> stumpff(double z)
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
inline void keplerShift(Vector& position, Vector& velocity, double mu, double dt)
{
    const double r0 = norm(position); // [m]
    if (dt == 0.0 || r0 == 0.0 || mu <= 0.0) {
        return;
    }
    const double rootMu = std::sqrt(mu);
    const double radial = dot(position, velocity) / r0;               // [m/s]
    const double alpha = 2.0 / r0 - dot(velocity, velocity) / mu;     // [1/m]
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
    const double r1 = norm(moved);
    const double fRate = rootMu / (r1 * r0) * (alpha * std::pow(chi, 3.0) * s - chi); // [1/s]
    const double gRate = 1.0 - chi * chi / r1 * c;
    for (int i = 0; i < 3; ++i) {
        velocity[i] = fRate * position[i] + gRate * velocity[i];
    }
    position = moved;
}

} // namespace sms::steps
