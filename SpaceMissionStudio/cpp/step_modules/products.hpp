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

/// The products of small vectors and matrices, each sum with one rounding per
/// step (fused multiply-adds), in the order in which numpy's BLAS makes them
/// on a processor that has this instruction. So a module gives the numbers of
/// the Python code that it replaces, to the last bit.

#pragma once

#include <array>
#include <cmath>
#include <utility>

namespace sms::steps {

using Vector = std::array<double, 3>;
using Matrix = std::array<Vector, 3>;

/// @brief The scalar product, as `numpy.dot` makes it (the 0.0 turns a -0.0 into 0.0, as a sum from 0 does).
inline double dot(const Vector& a, const Vector& b)
{
    return std::fma(a[2], b[2], std::fma(a[1], b[1], 0.0 + a[0] * b[0]));
}

/// @brief The length, as `numpy.linalg.norm` makes it.
inline double norm(const Vector& a)
{
    return std::sqrt(dot(a, a));
}

inline Matrix transposed(const Matrix& m)
{
    return { { { m[0][0], m[1][0], m[2][0] }, { m[0][1], m[1][1], m[2][1] }, { m[0][2], m[1][2], m[2][2] } } };
}

/// @brief `a @ b`.
inline Matrix product(const Matrix& a, const Matrix& b)
{
    const Matrix columns = transposed(b);
    Matrix out;
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) {
            out[i][j] = dot(a[i], columns[j]);
        }
    }
    return out;
}

/// @brief `m @ v`. The second term comes first, as in OpenBLAS's `dgemv_t`.
inline Vector product(const Matrix& m, const Vector& v)
{
    Vector out;
    for (int i = 0; i < 3; ++i) {
        out[i] = std::fma(m[i][2], v[2], std::fma(m[i][0], v[0], m[i][1] * v[1]));
    }
    return out;
}

/// @brief `m.T @ v`.
inline Vector transposedProduct(const Matrix& m, const Vector& v)
{
    const Matrix rows = transposed(m);
    return { dot(rows[0], v), dot(rows[1], v), dot(rows[2], v) };
}

/// @brief The length of the vector (x, y), correctly rounded as Python's
/// `math.hypot` is: the square root and one correction. Not std::hypot, which
/// rounds otherwise.
inline double hypot(double x, double y)
{
    double a = x * x;
    double b = y * y;
    const double root = std::sqrt(a + b);
    if (root == 0.0 || !std::isfinite(root)) {
        return root;
    }
    double aRest = std::fma(x, x, -a);
    double bRest = std::fma(y, y, -b);
    if (a < b) {
        std::swap(a, b);
        std::swap(aRest, bRest);
    }
    const double square = root * root;
    const double squareRest = std::fma(root, root, -square);
    return root + (((a - square) + b) + (aRest + bRest - squareRest)) / (2.0 * root);
}

/// @brief The length of a vector, correctly rounded as Python's `math.hypot` is: the squares and their sum with their
/// rounding errors, the square root and one correction.
inline double hypot(const Vector& v)
{
    double high = 0.0, low = 0.0; // the sum of the squares, and what its roundings left out
    for (const double x : v) {
        const double square = x * x;
        const double next = high + square;
        const double part = next - high;
        low += (high - (next - part)) + (square - part) + std::fma(x, x, -square);
        high = next;
    }
    const double root = std::sqrt(high + low);
    if (root == 0.0 || !std::isfinite(root)) {
        return root;
    }
    const double square = root * root;
    return root + ((high - square) + (low - std::fma(root, root, -square))) / (2.0 * root);
}

} // namespace sms::steps
