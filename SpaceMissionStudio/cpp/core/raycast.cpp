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


#include "raycast.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <utility>

namespace sms {

namespace {

constexpr double kInfinity = std::numeric_limits<double>::infinity();
constexpr std::size_t kLeafTriangles = 8; // triangles per leaf of a mesh's hierarchy

struct Interval
{
    double enter;
    double leave; // smaller than `enter` for a miss
};

double
dot(const Vec3& a, const Vec3& b)
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

Vec3
cross(const Vec3& a, const Vec3& b)
{
    return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
}

Vec3
minus(const Vec3& a, const Vec3& b)
{
    return {a[0] - b[0], a[1] - b[1], a[2] - b[2]};
}

/// The body-frame vector `v` in the part's own frame (the transpose of its rotation).
Vec3
toLocal(const Mat3& r, const Vec3& v)
{
    return {v[0] * r[0] + v[1] * r[3] + v[2] * r[6],
            v[0] * r[1] + v[1] * r[4] + v[2] * r[7],
            v[0] * r[2] + v[1] * r[5] + v[2] * r[8]};
}

/// The slab test against a box along the axes.
Interval
boxInterval(const Vec3& o, const Vec3& d, const Scene::Bounds& box)
{
    Interval found{-kInfinity, kInfinity};
    for (std::size_t k = 0; k < 3; ++k) {
        if (d[k] == 0.0) { // inside the slab, any distance; outside, none
            if (o[k] < box.low[k] || o[k] > box.high[k]) {
                return {kInfinity, -kInfinity};
            }
            continue;
        }
        const double inverse = 1.0 / d[k];
        const double t1 = (box.low[k] - o[k]) * inverse;
        const double t2 = (box.high[k] - o[k]) * inverse;
        found.enter = std::max(found.enter, std::min(t1, t2));
        found.leave = std::min(found.leave, std::max(t1, t2));
    }
    return found;
}

/// Where a ray crosses a curved shape's surfaces: at most four distances, the nearest first.
struct Crossings
{
    std::array<double, 4> at{};
    std::size_t count = 0;

    void add(double t)
    {
        if (!std::isfinite(t) || count == at.size()) {
            return;
        }
        std::size_t k = count++;
        for (; k > 0 && at[k - 1] > t; --k) {
            at[k] = at[k - 1];
        }
        at[k] = t;
    }
    void addRoots(double a, double b, double c) // of a t^2 + b t + c
    {
        if (std::abs(a) > 1.0e-14) {
            const double discriminant = b * b - 4.0 * a * c;
            if (discriminant >= 0.0) {
                const double root = std::sqrt(discriminant);
                add((-b - root) / (2.0 * a));
                add((-b + root) / (2.0 * a));
            }
        } else if (std::abs(b) > 1.0e-300) {
            add(-c / b);
        }
    }
};

Crossings
curvedCrossings(Scene::Shape shape, double r, double h, const Vec3& o, const Vec3& d)
{
    Crossings found;
    if (shape == Scene::Shape::Sphere) {
        found.addRoots(dot(d, d), 2.0 * dot(o, d), dot(o, o) - r * r);
        return found;
    }
    if (shape == Scene::Shape::Cylinder) {
        found.addRoots(
            d[0] * d[0] + d[1] * d[1], 2.0 * (o[0] * d[0] + o[1] * d[1]), o[0] * o[0] + o[1] * o[1] - r * r);
    } else { // a cone: the base at -h/2, the apex at +h/2
        const double k = r / h;
        const double gap = 0.5 * h - o[2];
        found.addRoots(d[0] * d[0] + d[1] * d[1] - k * k * d[2] * d[2],
                       2.0 * (o[0] * d[0] + o[1] * d[1] + k * k * gap * d[2]),
                       o[0] * o[0] + o[1] * o[1] - k * k * gap * gap);
    }
    if (d[2] != 0.0) {
        found.add((-0.5 * h - o[2]) / d[2]);
        found.add((0.5 * h - o[2]) / d[2]);
    }
    return found;
}

bool
insideCurved(Scene::Shape shape, double r, double h, const Vec3& x, double tolerance)
{
    if (shape == Scene::Shape::Sphere) {
        return dot(x, x) <= (r + tolerance) * (r + tolerance);
    }
    const double rho2 = x[0] * x[0] + x[1] * x[1];
    if (std::abs(x[2]) > 0.5 * h + tolerance) {
        return false;
    }
    if (shape == Scene::Shape::Cylinder) {
        return rho2 <= (r + tolerance) * (r + tolerance);
    }
    return std::sqrt(rho2) <= r * std::max((0.5 * h - x[2]) / h, 0.0) + tolerance;
}

/// The one interval of the ray inside a convex curved shape: of the pieces between its crossings, those whose
/// middle lies inside.
Interval
curvedInterval(Scene::Shape shape, double r, double h, const Vec3& o, const Vec3& d, double tolerance)
{
    const Crossings crossings = curvedCrossings(shape, r, h, o, d);
    Interval found{kInfinity, -kInfinity};
    double start = -kInfinity;
    for (std::size_t k = 0; k < crossings.count; ++k) {
        const double end = crossings.at[k];
        const double middle = std::isfinite(start) ? 0.5 * (start + end) : end - 1.0;
        const Vec3 x{o[0] + middle * d[0], o[1] + middle * d[1], o[2] + middle * d[2]};
        if (insideCurved(shape, r, h, x, tolerance)) {
            if (!std::isfinite(found.leave)) {
                found.enter = start;
            }
            found.leave = end;
        }
        start = end;
    }
    return found;
}

} // namespace

void
Scene::addPlanes(const Bounds& bounds,
                 const Mat3& rotation,
                 const Vec3& position,
                 std::span<const double> normals,
                 std::span<const double> offsets)
{
    if (normals.size() != 3 * offsets.size()) {
        throw std::invalid_argument("one offset for each normal");
    }
    Part part{.bounds = bounds, .rotation = rotation, .position = position, .shape = Shape::Planes};
    for (std::size_t k = 0; k < offsets.size(); ++k) {
        part.planes.push_back({{normals[3 * k], normals[3 * k + 1], normals[3 * k + 2]}, offsets[k]});
    }
    parts_.push_back(std::move(part));
}

void
Scene::addCurved(const Bounds& bounds,
                 const Mat3& rotation,
                 const Vec3& position,
                 Shape shape,
                 double radius_m,
                 double height_m)
{
    parts_.push_back(Part{.bounds = bounds,
                          .rotation = rotation,
                          .position = position,
                          .shape = shape,
                          .radius_m = radius_m,
                          .height_m = height_m});
}

void
Scene::addMesh(const Bounds& bounds, std::shared_ptr<const Mesh> mesh)
{
    parts_.push_back(Part{.bounds = bounds, .mesh = std::move(mesh)});
}

Scene::Mesh::Mesh(std::span<const double> corners)
{
    const std::size_t count = corners.size() / 9;
    std::vector<Bounds> boxes(count);
    std::vector<Vec3> centroids(count);
    const auto corner = [&corners](std::size_t triangle, std::size_t which) {
        const double* at = corners.data() + 9 * triangle + 3 * which;
        return Vec3{at[0], at[1], at[2]};
    };
    for (std::size_t i = 0; i < count; ++i) {
        const Vec3 a = corner(i, 0), b = corner(i, 1), c = corner(i, 2);
        for (std::size_t k = 0; k < 3; ++k) {
            boxes[i].low[k] = std::min({a[k], b[k], c[k]});
            boxes[i].high[k] = std::max({a[k], b[k], c[k]});
            centroids[i][k] = (a[k] + b[k] + c[k]) / 3.0;
        }
    }
    std::vector<std::size_t> order(count);
    std::iota(order.begin(), order.end(), std::size_t{0});

    // Splits the triangles of order[lo, hi) at the middle of their longest side, until they fit in a leaf.
    const auto build = [&](const auto& self, std::size_t lo, std::size_t hi) -> std::int64_t {
        const std::size_t index = nodes_.size();
        Bounds box = boxes[order[lo]];
        Bounds spread{centroids[order[lo]], centroids[order[lo]]};
        for (std::size_t i = lo; i < hi; ++i) {
            for (std::size_t k = 0; k < 3; ++k) {
                box.low[k] = std::min(box.low[k], boxes[order[i]].low[k]);
                box.high[k] = std::max(box.high[k], boxes[order[i]].high[k]);
                spread.low[k] = std::min(spread.low[k], centroids[order[i]][k]);
                spread.high[k] = std::max(spread.high[k], centroids[order[i]][k]);
            }
        }
        nodes_.push_back({box, -1, -1, lo, hi - lo});
        const Vec3 sides = minus(spread.high, spread.low);
        const std::size_t axis =
            static_cast<std::size_t>(std::max_element(sides.begin(), sides.end()) - sides.begin());
        if (hi - lo > kLeafTriangles && sides[axis] > 0.0) {
            std::stable_sort(order.begin() + static_cast<std::ptrdiff_t>(lo),
                             order.begin() + static_cast<std::ptrdiff_t>(hi),
                             [&](std::size_t i, std::size_t j) { return centroids[i][axis] < centroids[j][axis]; });
            const std::size_t middle = (lo + hi) / 2;
            const std::int64_t left = self(self, lo, middle);
            const std::int64_t right = self(self, middle, hi);
            nodes_[index].left = left;
            nodes_[index].right = right;
        }
        return static_cast<std::int64_t>(index);
    };
    if (count > 0) {
        build(build, 0, count);
    }
    triangles_.reserve(count);
    for (const std::size_t i : order) {
        const Vec3 a = corner(i, 0);
        triangles_.push_back({a, minus(corner(i, 1), a), minus(corner(i, 2), a)});
    }
}

double
Scene::Mesh::distance(const Vec3& o, const Vec3& d, double epsilon) const
{
    double best = kInfinity;
    if (nodes_.empty()) {
        return best;
    }
    // The hierarchy halves the triangles at each level, so 64 levels hold any mesh that fits in memory.
    std::array<std::int64_t, 65> waiting;
    std::size_t depth = 0;
    waiting[depth++] = 0;
    while (depth > 0) {
        const Node& node = nodes_[static_cast<std::size_t>(waiting[--depth])];
        const Interval box = boxInterval(o, d, node.bounds);
        if (!(box.enter <= box.leave && box.leave > epsilon && box.enter < best)) {
            continue;
        }
        if (node.left >= 0) {
            waiting[depth++] = node.right;
            waiting[depth++] = node.left;
            continue;
        }
        for (std::size_t i = node.start; i < node.start + node.count; ++i) { // Moeller-Trumbore
            const Triangle& triangle = triangles_[i];
            const Vec3 p = cross(d, triangle.edge2);
            const double determinant = dot(triangle.edge1, p);
            if (std::abs(determinant) <= 1.0e-18) {
                continue;
            }
            const double inverse = 1.0 / determinant;
            const Vec3 s = minus(o, triangle.a);
            const double u = dot(s, p) * inverse;
            const Vec3 q = cross(s, triangle.edge1);
            const double v = dot(d, q) * inverse;
            const double t = dot(triangle.edge2, q) * inverse;
            if (u >= 0.0 && v >= 0.0 && u + v <= 1.0 && t > epsilon && t < best) {
                best = t;
            }
        }
    }
    return best;
}

double
Scene::distance(const Part& part, const Vec3& origin, const Vec3& direction) const
{
    if (part.mesh) {
        return part.mesh->distance(origin, direction, epsilon_);
    }
    const Vec3 o = toLocal(part.rotation, minus(origin, part.position));
    const Vec3 d = toLocal(part.rotation, direction);
    Interval inside{-kInfinity, kInfinity};
    if (part.shape == Shape::Planes) { // Kay-Kajiya clipping
        for (const Plane& plane : part.planes) {
            const double denominator = dot(d, plane.normal);
            const double numerator = plane.offset - dot(o, plane.normal);
            if (denominator < 0.0) {
                inside.enter = std::max(inside.enter, numerator / denominator);
            } else if (denominator > 0.0) {
                inside.leave = std::min(inside.leave, numerator / denominator);
            } else if (numerator < 0.0) {
                return kInfinity; // along the plane, on its outer side
            }
        }
    } else {
        inside = curvedInterval(part.shape, part.radius_m, part.height_m, o, d, epsilon_);
    }
    // A ray that starts inside is blocked at once (distance 0).
    return inside.enter <= inside.leave && inside.leave > epsilon_ ? std::max(inside.enter, 0.0) : kInfinity;
}

Scene::Hit
Scene::nearest(const Vec3& origin, const Vec3& direction, std::span<const std::uint8_t> skip) const
{
    Hit best{kInfinity, -1};
    for (std::size_t k = 0; k < parts_.size(); ++k) {
        if (k < skip.size() && skip[k] != 0) {
            continue;
        }
        const Interval box = boxInterval(origin, direction, parts_[k].bounds);
        if (!(box.enter <= box.leave + epsilon_ && box.leave > epsilon_ && box.enter < best.distance)) {
            continue;
        }
        const double t = distance(parts_[k], origin, direction);
        if (t < best.distance) {
            best = {t, static_cast<std::int64_t>(k)};
        }
    }
    return best;
}

} // namespace sms
