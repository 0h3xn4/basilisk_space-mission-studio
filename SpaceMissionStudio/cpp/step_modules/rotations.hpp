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
/// The attitude's conversions as `Basilisk.utilities.RigidBodyKinematics` makes
/// them in Python, and the sums of vectors. A module gives the numbers of the
/// Python code that it replaces, to the last bit.

#pragma once

#include "products.hpp"

#include <algorithm>
#include <cmath>

namespace sms::steps {

inline Vector vector(const double from[3])
{
    return { from[0], from[1], from[2] };
}

inline Vector plus(const Vector& a, const Vector& b)
{
    return { a[0] + b[0], a[1] + b[1], a[2] + b[2] };
}

inline Vector minus(const Vector& a, const Vector& b)
{
    return { a[0] - b[0], a[1] - b[1], a[2] - b[2] };
}

inline Vector times(const Vector& a, double factor)
{
    return { a[0] * factor, a[1] * factor, a[2] * factor };
}

inline Vector over(const Vector& a, double divisor)
{
    return { a[0] / divisor, a[1] / divisor, a[2] / divisor };
}

/// @brief `numpy.cross(a, b)`.
inline Vector cross(const Vector& a, const Vector& b)
{
    return { a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] };
}

/// @brief `RigidBodyKinematics.MRP2C`.
inline Matrix mrpToMatrix(const Vector& q)
{
    const double size = norm(q);
    const double square = size * size;
    const double s = 1.0 - square;
    const double d = (1.0 + square) * (1.0 + square);
    Matrix c{ { { 4.0 * (2.0 * q[0] * q[0] - square) + s * s, 8.0 * q[0] * q[1] + 4.0 * q[2] * s,
                  8.0 * q[0] * q[2] - 4.0 * q[1] * s },
                { 8.0 * q[1] * q[0] - 4.0 * q[2] * s, 4.0 * (2.0 * q[1] * q[1] - square) + s * s,
                  8.0 * q[1] * q[2] + 4.0 * q[0] * s },
                { 8.0 * q[2] * q[0] + 4.0 * q[1] * s, 8.0 * q[2] * q[1] - 4.0 * q[0] * s,
                  4.0 * (2.0 * q[2] * q[2] - square) + s * s } } };
    for (Vector& row : c) {
        row = over(row, d);
    }
    return c;
}

/// @brief `RigidBodyKinematics.C2MRP`: through the Euler parameters, by Stanley's method.
inline Vector matrixToMrp(const Matrix& c)
{
    const double trace = c[0][0] + c[1][1] + c[2][2];
    const std::array<double, 4> squares{ (1.0 + trace) / 4.0, (1.0 + 2.0 * c[0][0] - trace) / 4.0,
                                         (1.0 + 2.0 * c[1][1] - trace) / 4.0, (1.0 + 2.0 * c[2][2] - trace) / 4.0 };
    const int largest = static_cast<int>(std::max_element(squares.begin(), squares.end()) - squares.begin());
    double root = std::sqrt(squares[largest]);
    std::array<double, 4> b{};
    if (largest == 0) {
        b = { root, (c[1][2] - c[2][1]) / 4.0 / root, (c[2][0] - c[0][2]) / 4.0 / root, (c[0][1] - c[1][0]) / 4.0 / root };
    } else {
        const int i = largest - 1;
        const int j = (i + 1) % 3;
        const int k = (i + 2) % 3;
        b[0] = (c[j][k] - c[k][j]) / 4.0 / root;
        if (b[0] < 0.0) {
            root = -root;
            b[0] = -b[0];
        }
        b[largest] = root;
        b[j + 1] = (c[i][j] + c[j][i]) / 4.0 / root;
        b[k + 1] = (c[k][i] + c[i][k]) / 4.0 / root;
    }
    return { b[1] / (1.0 + b[0]), b[2] / (1.0 + b[0]), b[3] / (1.0 + b[0]) };
}

} // namespace sms::steps
