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
#include <cstddef>
#include <vector>

namespace sms::steps {

inline Vector vector(const double from[3])
{
    return { from[0], from[1], from[2] };
}

/// @brief Three numbers from Python, from the place `first` on.
inline Vector fromPython(const std::vector<double>& v, std::size_t first = 0)
{
    return { v.at(first), v.at(first + 1), v.at(first + 2) };
}

/// @brief Nine numbers from Python, row by row.
inline Matrix matrixFromPython(const std::vector<double>& m)
{
    return { fromPython(m), fromPython(m, 3), fromPython(m, 6) };
}

inline Matrix matrix(const double from[3][3])
{
    return { vector(from[0]), vector(from[1]), vector(from[2]) };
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

/// @brief `RigidBodyKinematics.C2EP`, by Stanley's method.
inline std::array<double, 4> matrixToEulerParameters(const Matrix& c)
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
    return b;
}

/// @brief `RigidBodyKinematics.C2MRP`.
inline Vector matrixToMrp(const Matrix& c)
{
    const std::array<double, 4> b = matrixToEulerParameters(c);
    return { b[1] / (1.0 + b[0]), b[2] / (1.0 + b[0]), b[3] / (1.0 + b[0]) };
}

/// @brief `RigidBodyKinematics.C2PRV` [rad].
inline Vector matrixToRotation(const Matrix& c)
{
    const std::array<double, 4> b = matrixToEulerParameters(c);
    const double sine = hypot(b[1], hypot(b[2], b[3]));
    if (sine == 0.0) {
        return {};
    }
    const double angle = 2.0 * std::atan2(sine, b[0]);
    return { b[1] / sine * angle, b[2] / sine * angle, b[3] / sine * angle };
}

/// @brief `RigidBodyKinematics.MRP2EP`.
inline std::array<double, 4> mrpToEulerParameters(const Vector& q)
{
    const double size = norm(q);
    const double sum = 1.0 + size * size;
    return { (1.0 - size * size) / sum, 2.0 * q[0] / sum, 2.0 * q[1] / sum, 2.0 * q[2] / sum };
}

/// @brief `RigidBodyKinematics.EP2MRP`.
inline Vector eulerParametersToMrp(double scalar, const Vector& q)
{
    return over(q, scalar >= 0.0 ? 1.0 + scalar : scalar - 1.0);
}

/// @brief `RigidBodyKinematics.addMRP`: the attitude `first`, and then `second`.
inline Vector mrpAfter(const Vector& first, const Vector& second)
{
    if (first[0] == -second[0] && first[1] == -second[1] && first[2] == -second[2]) {
        return {};
    }
    const std::array<double, 4> a = mrpToEulerParameters(first), b = mrpToEulerParameters(second);
    const Vector p{ a[1], a[2], a[3] }, q{ b[1], b[2], b[3] };
    const Vector turned{ a[2] * b[3] - a[3] * b[2], a[3] * b[1] - a[1] * b[3], a[1] * b[2] - a[2] * b[1] };
    return eulerParametersToMrp(a[0] * b[0] - dot(p, q), plus(plus(times(p, b[0]), times(q, a[0])), turned));
}

} // namespace sms::steps
