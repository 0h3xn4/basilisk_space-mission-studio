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

/// Positions above the Earth's ellipsoid, as `engine/geodesy.py` calculates them.

#pragma once

#include "products.hpp"

#include <cmath>
#include <numbers>

namespace sms::steps {

/// @brief A position above the WGS-84 ellipsoid.
struct Geodetic {
    double latitude, longitude; // [rad]
    double altitude;            // [m]
};

/// `geodesy.pcpf_to_geodetic` on the WGS-84 ellipsoid.
inline Geodetic geodetic(const Vector& r)
{
    constexpr double kRadius = 6378137.0; // [m] WGS-84 semi-major axis
    constexpr double kFlattening = 1.0 / 298.257223563;
    constexpr double kE2 = kFlattening * (2.0 - kFlattening);
    const double p = hypot(r[0], r[1]);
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

} // namespace sms::steps
