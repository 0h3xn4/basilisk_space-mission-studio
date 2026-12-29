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

#include "footprint.h"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <tuple>

namespace sms {

namespace {

constexpr double kPi = std::numbers::pi;
constexpr double kDegree = kPi / 180.0;
constexpr double kStep = 3.0 * kDegree;     // [rad] between two frames the outline is worked out this often
constexpr double kWidest = 45.0 * kDegree;  // [rad] frames farther apart than this are not joined
constexpr double kMove = 1.0 * kDegree;     // [rad] on the ground: the strip goes on when an edge has moved so far
constexpr double kMovePart = 0.1;           // [-] or by this part of the footprint's size
constexpr double kPiece = 4.0 * kDegree;    // [rad] the size of a filled outline's triangles: they stay near the ground
constexpr int kHalvings = 40;               // [-] of the search for the horizon

/// The body's ellipsoid as a sphere of radius 1: there a line stays a line, and what touches still touches.
struct Round
{
    explicit Round(const Ellipsoid& body) : body_(body) {}
    Vec3 in(const Vec3& v) const { return {v.x / body_.equatorial, v.y / body_.equatorial, v.z / body_.polar}; }
    Vec3 out(const Vec3& v) const { return {v.x * body_.equatorial, v.y * body_.equatorial, v.z * body_.polar}; }

  private:
    Ellipsoid body_;
};

/// Two unit vectors across the unit vector `axis` and each other.
std::pair<Vec3, Vec3>
across(const Vec3& axis)
{
    const Vec3 u = unit(cross(axis, std::abs(axis.x) < 0.9 ? Vec3{1.0, 0.0, 0.0} : Vec3{0.0, 1.0, 0.0}));
    return {u, cross(axis, u)};
}

double
angleBetween(const Vec3& a, const Vec3& b)
{
    return std::atan2(length(cross(a, b)), dot(a, b));
}

/// Into how many parts an arc is cut so that each stays near the ground.
int
partsOf(double angle)
{
    return std::max(1, static_cast<int>(std::ceil(angle / kPiece)));
}

/// Whether a direction is inside the loop of a look: on a plane where the distance from the middle is the angle from the
/// axis (so also a loop wider than a half space has an inside), the number of edges to one side.
class Inside
{
  public:
    explicit Inside(const GroundLook& look) : axis_(look.axis)
    {
        std::tie(u_, w_) = across(axis_);
        for (const Vec3& d : look.loop) {
            flat_.push_back(flat(d));
        }
    }
    bool operator()(const Vec3& direction) const
    {
        const auto [x, y] = flat(direction);
        bool inside = false;
        for (std::size_t i = 0, j = flat_.size() - 1; i < flat_.size(); j = i++) {
            const auto [xi, yi] = flat_[i];
            const auto [xj, yj] = flat_[j];
            if ((yi > y) != (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) {
                inside = !inside;
            }
        }
        return inside;
    }

  private:
    std::pair<double, double> flat(const Vec3& d) const
    {
        const double along = dot(d, axis_), x = dot(d, u_), y = dot(d, w_), side = std::sqrt(x * x + y * y);
        if (side <= 0.0) {
            return {along < 0.0 ? kPi : 0.0, 0.0}; // straight away from the axis: every way is the same
        }
        const double scale = std::atan2(side, along) / side;
        return {x * scale, y * scale};
    }
    Vec3 axis_, u_, w_;
    std::vector<std::pair<double, double>> flat_;
};

/// The first point of the unit sphere on the ray from `from` along `way`.
std::optional<Vec3>
hit(const Vec3& from, const Vec3& way)
{
    const double a = dot(way, way), b = dot(from, way), c = dot(from, from) - 1.0;
    const double under = b * b - a * c;
    if (b >= 0.0 || under < 0.0) {
        return std::nullopt;
    }
    return from + way * ((-b - std::sqrt(under)) / a);
}

/// The unit vertical of the ellipsoid at its point `p`.
Vec3
vertical(const Vec3& p, const Ellipsoid& body)
{
    const double a2 = body.equatorial * body.equatorial, b2 = body.polar * body.polar;
    return unit({p.x / a2, p.y / a2, p.z / b2});
}

double
sineOfElevation(const Vec3& at, const Vec3& site, const Vec3& up)
{
    return dot(unit(at - site), up);
}

/// The circle on the ground from inside which the spacecraft is at least `elevation` [deg] above the horizon.
std::vector<Vec3>
elevationCircle(const Vec3& at, double elevation, std::size_t points, const Ellipsoid& body)
{
    const Round round(body);
    const Vec3 from = round.in(at), down = unit(-at);
    const auto [u, w] = across(down);
    const double least = std::sin(elevation * kDegree);
    std::vector<Vec3> out;
    for (std::size_t k = 0; k < points; ++k) {
        const double t = 2.0 * kPi * static_cast<double>(k) / static_cast<double>(points);
        const Vec3 side = u * std::cos(t) + w * std::sin(t);
        double low = 0.0, high = kPi / 2.0;
        Vec3 last = round.out(*hit(from, round.in(down)));
        for (int i = 0; i < kHalvings; ++i) {
            const double middle = (low + high) / 2.0;
            const std::optional<Vec3> point = hit(from, round.in(down * std::cos(middle) + side * std::sin(middle)));
            const Vec3 site = point ? round.out(*point) : Vec3{};
            if (point && sineOfElevation(at, site, vertical(site, body)) >= least) {
                low = middle;
                last = site;
            } else {
                high = middle;
            }
        }
        out.push_back(last);
    }
    return out;
}

/// The horizon as the spacecraft sees it, on the unit sphere: a circle around the line to the spacecraft.
class Horizon
{
  public:
    explicit Horizon(const Vec3& from)
    {
        const double away = dot(from, from);
        middle_ = from * (1.0 / away);
        radius_ = std::sqrt(1.0 - 1.0 / away);
        std::tie(u_, w_) = across(unit(from));
    }
    Vec3 at(double angle) const { return middle_ + (u_ * std::cos(angle) + w_ * std::sin(angle)) * radius_; }
    double angle(const Vec3& p) const { return std::atan2(dot(p - middle_, w_), dot(p - middle_, u_)); }

  private:
    Vec3 middle_, u_, w_;
    double radius_ = 0.0;
};

} // namespace

std::vector<Vec3>
groundOutline(const GroundLook& look, const Standpoint& from, const Ellipsoid& body)
{
    const Round round(body);
    const Vec3 eye = round.in(from.at);
    const std::size_t count = look.loop.size();
    if (count < 3 || dot(eye, eye) <= 1.0) {
        return {};
    }
    if (look.leastElevation >= 0.0) {
        return elevationCircle(from.at, look.leastElevation, count, body);
    }
    const Turn back = from.turn.back();
    const Inside inside(look);
    const auto seen = [&](const Vec3& p) { return inside(unit(back * (round.out(p) - from.at))); };
    const auto ray = [&](const Vec3& direction) { return hit(eye, round.in(from.turn * direction)); };
    std::vector<std::optional<Vec3>> hits;
    std::size_t first = count; // the first direction that hits, after one that misses
    for (const Vec3& direction : look.loop) {
        hits.push_back(ray(direction));
    }
    const auto found = static_cast<std::size_t>(std::count_if(hits.begin(), hits.end(), [](const auto& h) { return h.has_value(); }));
    const Horizon horizon(eye);
    std::vector<Vec3> out(count);
    if (found == 0 || (found == count && dot(look.axis, look.loop.front()) < 0.0)) {
        // No edge on the ground: all of it that can be seen, or nothing. The same for a loop around all but a hole.
        for (std::size_t k = 0; k < count; ++k) {
            const Vec3 p = horizon.at(2.0 * kPi * static_cast<double>(k) / static_cast<double>(count));
            if (found == 0 && !seen(p)) {
                return {};
            }
            out[k] = round.out(p);
        }
        return out;
    }
    for (std::size_t k = 0; k < count; ++k) {
        if (hits[k]) {
            out[k] = round.out(*hits[k]);
            if (!hits[(k + count - 1) % count]) {
                first = k;
            }
        }
    }
    if (found == count) {
        return out;
    }
    /// Where the edge of the look between a direction that hits and the next that misses meets the horizon.
    const auto meets = [&](const Vec3& hitting, const Vec3& missing) {
        Vec3 low = hitting, high = missing;
        for (int i = 0; i < kHalvings; ++i) {
            const Vec3 middle = unit(low + high);
            (ray(middle) ? low : high) = middle;
        }
        return horizon.angle(*ray(low));
    };
    for (std::size_t step = 0; step < count;) { // from a direction that hits, once around
        const std::size_t k = (first + step) % count;
        std::size_t missed = 0;
        while (!hits[(k + 1 + missed) % count]) {
            ++missed;
        }
        if (missed > 0) {
            const std::size_t next = (k + 1 + missed) % count;
            const double start = meets(look.loop[k], look.loop[(k + 1) % count]);
            const double end = meets(look.loop[next], look.loop[(next + count - 1) % count]);
            double way = std::remainder(end - start, 2.0 * kPi);
            const double around = way > 0.0 ? way - 2.0 * kPi : way + 2.0 * kPi;
            if (!seen(horizon.at(start + way / 2.0)) && seen(horizon.at(start + around / 2.0))) {
                way = around;
            }
            for (std::size_t i = 0; i < missed; ++i) {
                const double part = missed == 1 ? 0.5 : static_cast<double>(i) / static_cast<double>(missed - 1);
                out[(k + 1 + i) % count] = round.out(horizon.at(start + way * part));
            }
        }
        step += 1 + missed;
    }
    return out;
}

bool
seesSite(const GroundLook& look, const Standpoint& from, const Vec3& site, const Vec3& up)
{
    const double least = std::sin(std::max(0.0, look.leastElevation) * kDegree);
    if (sineOfElevation(from.at, site, up) < least) {
        return false;
    }
    return look.leastElevation >= 0.0 || Inside(look)(unit(from.turn.back() * (site - from.at)));
}

std::vector<Vec3>
dense(const std::vector<Vec3>& outline, const Ellipsoid& body)
{
    std::vector<Vec3> out;
    const Round round(body);
    for (std::size_t k = 0; k < outline.size(); ++k) {
        const Vec3 from = round.in(outline[k]), to = round.in(outline[(k + 1) % outline.size()]);
        const int parts = partsOf(angleBetween(from, to));
        out.push_back(outline[k]);
        for (int part = 1; part < parts; ++part) {
            out.push_back(round.out(unit(from * (parts - part) + to * part, from)));
        }
    }
    return out;
}

std::vector<Vec3>
filled(const std::vector<Vec3>& corners, const Ellipsoid& body)
{
    std::vector<Vec3> out;
    if (corners.empty()) {
        return out;
    }
    const std::vector<Vec3> outline = dense(corners, body);
    const Round round(body);
    Vec3 sum;
    for (const Vec3& p : outline) {
        sum = sum + round.in(p);
    }
    const Vec3 middle = unit(sum, round.in(outline.front()));
    double wide = 0.0;
    for (const Vec3& p : outline) {
        wide = std::max(wide, angleBetween(middle, round.in(p)));
    }
    const int rings = partsOf(wide);
    const auto at = [&](std::size_t k, int ring) {
        const Vec3 edge = round.in(outline[k % outline.size()]);
        return round.out(unit(middle * (rings - ring) + edge * ring, middle));
    };
    for (std::size_t k = 0; k < outline.size(); ++k) {
        for (int ring = 0; ring < rings; ++ring) {
            const Vec3 a = at(k, ring), b = at(k, ring + 1), c = at(k + 1, ring + 1), d = at(k + 1, ring);
            out.insert(out.end(), {a, b, c});
            if (ring > 0) {
                out.insert(out.end(), {a, c, d});
            }
        }
    }
    return out;
}

void
addSwept(std::vector<Vec3>& to, const std::vector<Vec3>& before, const std::vector<Vec3>& after, const Ellipsoid& body)
{
    if (before.size() != after.size()) {
        return;
    }
    const Round round(body);
    for (std::size_t k = 0; k < before.size(); ++k) {
        const std::size_t next = (k + 1) % before.size();
        const Vec3 a0 = round.in(before[k]), a1 = round.in(before[next]);
        const Vec3 b0 = round.in(after[k]), b1 = round.in(after[next]);
        const int parts = partsOf(std::max(angleBetween(a0, a1), angleBetween(b0, b1)));
        Vec3 a = before[k], b = after[k];
        for (int part = 1; part <= parts; ++part) {
            const bool last = part == parts;
            const Vec3 c = last ? before[next] : round.out(unit(a0 * (parts - part) + a1 * part, a0));
            const Vec3 d = last ? after[next] : round.out(unit(b0 * (parts - part) + b1 * part, b0));
            to.insert(to.end(), {a, c, d, a, d, b});
            a = c;
            b = d;
        }
    }
}

std::optional<Standpoint>
standpoint(const MissionData& data, const CraftData& craft, std::size_t k)
{
    if (craft.nominal || k >= craft.positions.rows() || k >= craft.attitudes.rows()) {
        return std::nullopt;
    }
    const std::optional<Turn> fixed = data.fixedAxes(k);
    if (!fixed) {
        return std::nullopt;
    }
    return Standpoint{*fixed * craft.positions.vector(k), *fixed * craft.attitudes.bodyTurn(k)};
}

namespace {

/// The turn by `part` of the way from `a` to `b`, about their one axis.
Turn
between(const Turn& a, const Turn& b, double part)
{
    const Turn way = b * a.back();
    const Vec3 twist{way.m[7] - way.m[5], way.m[2] - way.m[6], way.m[3] - way.m[1]};
    const double angle = std::atan2(length(twist), way.m[0] + way.m[4] + way.m[8] - 1.0);
    return length(twist) > 0.0 ? Turn::about(unit(twist), angle * part) * a : a;
}

double
angleOf(const Turn& way)
{
    return std::acos(std::clamp((way.m[0] + way.m[4] + way.m[8] - 1.0) / 2.0, -1.0, 1.0));
}

/// The way between two frames: the cubic through both places and velocities, and one steady turn of the spacecraft and of
/// the body below it.
class Between
{
  public:
    Between(const MissionData& data, const CraftData& craft, std::size_t k)
      : seconds_(data.times.number(k) - data.times.number(k - 1)), r0_(craft.positions.vector(k - 1)),
        r1_(craft.positions.vector(k)), v0_(craft.velocities.vector(k - 1)), v1_(craft.velocities.vector(k)),
        body0_(craft.attitudes.bodyTurn(k - 1)), body1_(craft.attitudes.bodyTurn(k)), fixed0_(*data.fixedAxes(k - 1)),
        fixed1_(*data.fixedAxes(k)),
        went_(angleBetween(r0_, r1_)), turned_(angleOf(body1_ * body0_.back()))
    {
    }
    /// The larger of the angles that the spacecraft went and turned.
    double widest() const { return std::max(went_, turned_); }
    /// [rad] about how far the look goes over the ground, for a body of this radius [km].
    double overGround(double radius) const { return std::max(went_, turned_ * length(r0_) / radius); }
    Standpoint at(double s) const
    {
        const double s2 = s * s, s3 = s2 * s;
        const Vec3 r = r0_ * (2.0 * s3 - 3.0 * s2 + 1.0) + v0_ * ((s3 - 2.0 * s2 + s) * seconds_) +
                       r1_ * (3.0 * s2 - 2.0 * s3) + v1_ * ((s3 - s2) * seconds_);
        const Turn fixed = between(fixed0_, fixed1_, s);
        return {fixed * r, fixed * between(body0_, body1_, s)};
    }

  private:
    double seconds_;
    Vec3 r0_, r1_, v0_, v1_;
    Turn body0_, body1_, fixed0_, fixed1_;
    double went_, turned_;
};

} // namespace

std::vector<Vec3>
GroundStrip::grow(const MissionData& data, const CraftData& craft, const GroundLook& look)
{
    std::vector<Vec3> made;
    const Ellipsoid body = data.ellipsoid();
    const std::size_t before = all_;
    for (std::size_t k = corners_.size(); k < data.times.rows(); ++k) {
        const std::optional<Standpoint> now = standpoint(data, craft, k);
        std::optional<Standpoint> end = ends_.empty() ? std::nullopt : ends_.back();
        const auto take = [&](const Standpoint& from, bool joined) {
            std::vector<Vec3> outline = groundOutline(look, from, body);
            if (outline.empty()) {
                last_.clear();
                end.reset();
                return;
            }
            if (joined && last_.size() == outline.size()) {
                double moved = 0.0, size = 0.0;
                for (std::size_t i = 0; i < outline.size(); ++i) {
                    moved = std::max(moved, length(outline[i] - last_[i]));
                    size = std::max(size, length(outline[i] - outline.front()));
                }
                if (moved < std::min(kMove * body.equatorial, kMovePart * size)) {
                    return;
                }
                addSwept(made, last_, outline, body);
            } else {
                const std::vector<Vec3> area = filled(outline, body);
                made.insert(made.end(), area.begin(), area.end());
            }
            last_ = std::move(outline);
            end = from;
        };
        if (now) {
            int steps = 0;
            if (k > 0 && standpoint(data, craft, k - 1)) {
                const Between way(data, craft, k);
                if (way.widest() < kWidest) {
                    steps = std::max(1, static_cast<int>(std::ceil(way.overGround(body.equatorial) / kStep)));
                    for (int i = 1; i < steps; ++i) {
                        take(way.at(static_cast<double>(i) / steps), true);
                    }
                }
            }
            take(*now, steps > 0);
        } else {
            last_.clear();
            end.reset();
        }
        all_ = before + made.size();
        corners_.push_back(all_);
        ends_.push_back(end);
    }
    return made;
}

std::vector<Vec3>
GroundStrip::end(std::size_t frame, const GroundLook& look, const Ellipsoid& body) const
{
    return frame < ends_.size() && ends_[frame] ? groundOutline(look, *ends_[frame], body) : std::vector<Vec3>{};
}

} // namespace sms
