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
/// Times, angles and sums as the Python code and NumPy make them.

#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace sms::steps {

constexpr double pi = 3.14159265358979323846;

inline double seconds(uint64_t nanos)
{
    return static_cast<double>(nanos) * 1.0e-9;
}

inline double degrees(double angle)
{
    return angle * (180.0 / pi);
}

/// @brief The sum of numbers as `numpy.add.reduce` makes it, in pairs of blocks.
inline double pairwiseSum(const double* values, std::size_t count)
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

/// @brief The remainder with the divisor's sign, as Python's `%`.
inline double modulo(double a, double b)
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

} // namespace sms::steps
