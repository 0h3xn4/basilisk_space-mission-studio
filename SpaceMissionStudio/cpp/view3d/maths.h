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
//
// Vectors, turns and places in double precision: kilometres, in the run's inertial frame unless a name says
// otherwise. Only what the 3D views need.

#pragma once

#include <algorithm>
#include <array>
#include <cmath>

namespace sms {

struct Vec3
{
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;

    Vec3 operator+(const Vec3& o) const { return {x + o.x, y + o.y, z + o.z}; }
    Vec3 operator-(const Vec3& o) const { return {x - o.x, y - o.y, z - o.z}; }
    Vec3 operator-() const { return {-x, -y, -z}; }
    Vec3 operator*(double k) const { return {x * k, y * k, z * k}; }
    bool operator==(const Vec3&) const = default;
};

inline double
dot(const Vec3& a, const Vec3& b)
{
    return a.x * b.x + a.y * b.y + a.z * b.z;
}

inline Vec3
cross(const Vec3& a, const Vec3& b)
{
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}

inline double
length(const Vec3& a)
{
    return std::sqrt(dot(a, a));
}

/// `a` with length 1, or `otherwise` when it has none.
inline Vec3
unit(const Vec3& a, const Vec3& otherwise = {0.0, 0.0, 0.0})
{
    const double size = length(a);
    return size > 0.0 ? a * (1.0 / size) : otherwise;
}

/// A turn as a matrix, row by row.
struct Turn
{
    std::array<double, 9> m{1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0};

    Vec3 operator*(const Vec3& v) const
    {
        return {m[0] * v.x + m[1] * v.y + m[2] * v.z, m[3] * v.x + m[4] * v.y + m[5] * v.z,
                m[6] * v.x + m[7] * v.y + m[8] * v.z};
    }
    Turn operator*(const Turn& o) const
    {
        Turn out;
        for (std::size_t r = 0; r < 3; ++r) {
            for (std::size_t c = 0; c < 3; ++c) {
                out.m[3 * r + c] = m[3 * r] * o.m[c] + m[3 * r + 1] * o.m[3 + c] + m[3 * r + 2] * o.m[6 + c];
            }
        }
        return out;
    }
    /// The turn back.
    Turn back() const { return {{m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]}}; }

    /// About the unit vector `axis`, by `angle` [rad], right-handed.
    static Turn about(const Vec3& axis, double angle)
    {
        const double c = std::cos(angle), s = std::sin(angle), k = 1.0 - c;
        const auto& [x, y, z] = axis;
        return {{c + x * x * k, x * y * k - z * s, x * z * k + y * s, y * x * k + z * s, c + y * y * k,
                 y * z * k - x * s, z * x * k - y * s, z * y * k + x * s, c + z * z * k}};
    }
    /// The turn whose columns are the three given axes.
    static Turn columns(const Vec3& a, const Vec3& b, const Vec3& c)
    {
        return {{a.x, b.x, c.x, a.y, b.y, c.y, a.z, b.z, c.z}};
    }
    /// A turn that takes x to the unit vector `to`.
    static Turn alongX(const Vec3& to)
    {
        const Vec3 side = unit(cross(std::abs(to.z) < 0.9 ? Vec3{0.0, 0.0, 1.0} : Vec3{0.0, 1.0, 0.0}, to));
        return columns(to, side, cross(to, side));
    }
};

/// Where a thing is: turned, scaled, then moved.
struct Place
{
    Vec3 at;
    Turn turn;
    double scale = 1.0;

    Vec3 operator*(const Vec3& v) const { return at + turn * (v * scale); }
    /// A place given in this one.
    Place operator*(const Place& inner) const { return {*this * inner.at, turn * inner.turn, scale * inner.scale}; }
    /// The point of this place's own coordinates that is at `v`.
    Vec3 inside(const Vec3& v) const { return turn.back() * (v - at) * (1.0 / scale); }
};

} // namespace sms
