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

#include "mission_scene.h"

#include <QJsonArray>

#include <cmath>
#include <numbers>

namespace sms {

namespace {

constexpr double kPi = std::numbers::pi;
constexpr double kDegree = kPi / 180.0;
constexpr Vec3 kNorth{0.0, 0.0, 1.0};
constexpr double kObliquity = 23.43928 * kDegree; // [rad] of the J2000 ecliptic (engine/orrery.py)
constexpr double kTrailPart = 0.1;                // [-] of the run's frames shown as a trail
constexpr double kAboveSurface = 1.0015;          // [-] of the radius: tracks and rings, clear of the body's facets
constexpr int kRingPoints = 128;
constexpr double kRingStep = 0.01; // [deg] a ring is made again when its radius changes by more
constexpr double kSkyRadius = 5.0e6;
constexpr double kSunAway = 1.0e7; // [km] from the camera: behind everything a run shows
constexpr double kWidestLens = 150.0;
constexpr std::size_t kStripPiece = 900'000; // [-] corners in one piece of a strip (11 MB)
constexpr std::size_t kStripPieces = 6;       // [-] of them; then the oldest goes
constexpr double kPlanetPx = 7.0, kSunDotPx = 14.0;
constexpr double kBeforeGround = 0.003; // [-] of its distance: a wide line on the ground is drawn nearer than it is
constexpr double kHead = 0.2, kHeadWidth = 0.055; // [-] of an arrow's length: the head's length and radius
const Vec3 kOrbitView = unit({1.0, 1.0, 0.6});

QColor
colourOf(const QJsonValue& value)
{
    return QColor(value.toString());
}

Vec3
direction(double latitude, double longitude)
{
    return {std::cos(latitude) * std::cos(longitude), std::cos(latitude) * std::sin(longitude), std::sin(latitude)};
}

void
push(std::vector<float>& to, const Vec3& v)
{
    to.push_back(static_cast<float>(v.x));
    to.push_back(static_cast<float>(v.y));
    to.push_back(static_cast<float>(v.z));
}

std::vector<float>
single(const std::vector<double>& values)
{
    return {values.begin(), values.end()};
}

/// The point of the ellipsoid (just above it) in the direction `u`, fixed to the body.
Vec3
surfacePoint(const MissionData& data, const Vec3& u)
{
    const double a = data.bodyRadius * kAboveSurface, b = a * (1.0 - data.flattening);
    return u * (1.0 / std::sqrt((u.x * u.x + u.y * u.y) / (a * a) + u.z * u.z / (b * b)));
}

/// A point of the ellipsoid, as high above it as surfacePoint().
Vec3
raised(const Vec3& p)
{
    return p * kAboveSurface;
}

/// The Earth central angle [deg] from a station to the edge of what it sees above its elevation mask eps, for a
/// spacecraft at altitude h above a sphere of radius R: acos(R / (R + h) cos eps) - eps (Wertz and Larson, Space
/// Mission Analysis and Design, 3rd ed., section 5.2).
double
visibilityAngle(double radius, double altitude, double leastElevation)
{
    if (altitude <= 0.0 || radius <= 0.0) {
        return 0.0;
    }
    const double mask = leastElevation * kDegree;
    return std::max(0.0, (std::acos(std::min(1.0, radius / (radius + altitude) * std::cos(mask))) - mask) / kDegree);
}

/// A cone from `apex` about the unit `axis`, of half-angle `half` [deg] up to 180 and slant length `slant`, with its
/// end closed: triangles, corner by corner.
std::vector<Vec3>
coneTriangles(const Vec3& apex, const Vec3& axis, double half, double slant, int sides)
{
    const Vec3 u = unit(cross(axis, std::abs(axis.x) < 0.9 ? Vec3{1.0, 0.0, 0.0} : Vec3{0.0, 1.0, 0.0}));
    const Vec3 w = cross(axis, u);
    const double angle = std::clamp(half, 0.0, 180.0) * kDegree;
    const Vec3 centre = apex + axis * (slant * std::cos(angle));
    const auto edge = [&](int k) {
        const double t = 2.0 * kPi * k / sides;
        return centre + (u * std::cos(t) + w * std::sin(t)) * (slant * std::sin(angle));
    };
    std::vector<Vec3> out;
    for (int k = 0; k < sides; ++k) {
        out.insert(out.end(), {apex, edge(k), edge(k + 1), centre, edge(k + 1), edge(k)});
    }
    return out;
}

QJsonArray
list(const Vec3& v)
{
    return {v.x, v.y, v.z};
}

QString
colourName(const std::array<float, 4>& light)
{
    const auto value = [](double v) {
        return static_cast<float>(v <= 0.0031308 ? 12.92 * v : 1.055 * std::pow(v, 1.0 / 2.4) - 0.055);
    };
    return QColor::fromRgbF(value(light[0]), value(light[1]), value(light[2])).name();
}

const QStringList&
toggleNames()
{
    static const QStringList names{
      QStringLiteral("paths"),    QStringLiteral("trails"),     QStringLiteral("axes"),  QStringLiteral("headings"),
      QStringLiteral("estimates"), QStringLiteral("cones"),     QStringLiteral("stations"), QStringLiteral("labels"),
      QStringLiteral("stars"),    QStringLiteral("groundTrack"), QStringLiteral("sunSensors"),
      QStringLiteral("footprints"), QStringLiteral("strips"),    QStringLiteral("targets")};
    return names;
}

} // namespace

MissionStyle
MissionStyle::read(const QJsonObject& spec)
{
    MissionStyle style;
    style.crafts.clear();
    style.mode = spec[u"mode"].toString();
    for (const QJsonValue craft : spec[u"crafts"].toArray()) {
        style.crafts.push_back(colourOf(craft));
    }
    if (style.crafts.empty()) {
        style.crafts.emplace_back(Qt::white);
    }
    style.tracks.clear();
    for (const QJsonValue track : spec[u"tracks"].toArray()) {
        style.tracks.push_back(colourOf(track));
    }
    if (style.tracks.empty()) { // a style that names none: as the orbit
        style.tracks = style.crafts;
    }
    for (qsizetype k = 0; k < 3; ++k) {
        style.axes[static_cast<std::size_t>(k)] = colourOf(spec[u"axes"][k]);
    }
    style.space = colourOf(spec[u"space"]);
    style.sun = colourOf(spec[u"sun"]);
    style.plain = colourOf(spec[u"plain"]);
    style.atmosphere = colourOf(spec[u"atmosphere"]);
    style.nadir = colourOf(spec[u"nadir"]);
    style.velocity = colourOf(spec[u"velocity"]);
    style.station = colourOf(spec[u"station"]);
    style.stationOutline = colourOf(spec[u"station_outline"]);
    style.link = colourOf(spec[u"link"]);
    style.fieldOfView = colourOf(spec[u"fov"]);
    style.plume = colourOf(spec[u"plume"]);
    style.coneOpacity = spec[u"cone_opacity"].toDouble(style.coneOpacity);
    style.pathOpacity = spec[u"path_opacity"].toDouble(style.pathOpacity);
    style.ringOpacity = spec[u"ring_opacity"].toDouble(style.ringOpacity);
    style.ringContactOpacity = spec[u"ring_contact_opacity"].toDouble(style.ringContactOpacity);
    style.trackOpacity = spec[u"track_opacity"].toDouble(style.trackOpacity);
    style.futureTrackOpacity = spec[u"future_track_opacity"].toDouble(style.futureTrackOpacity);
    style.footprintOpacity = spec[u"footprint_opacity"].toDouble(style.footprintOpacity);
    style.stripOpacity = spec[u"strip_opacity"].toDouble(style.stripOpacity);
    style.beamOpacity = spec[u"beam_opacity"].toDouble(style.beamOpacity);
    style.footprintPx = spec[u"footprint_px"].toDouble(style.footprintPx);
    style.orbitPx = spec[u"orbit_px"].toDouble(style.orbitPx);
    style.trackPx = spec[u"track_px"].toDouble(style.trackPx);
    style.arrowPx = spec[u"arrow_px"].toDouble(style.arrowPx);
    style.sunPx = spec[u"sun_px"].toDouble(style.sunPx);
    style.targetPx = spec[u"target_px"].toDouble(style.targetPx);
    style.stationPx = spec[u"station_px"].toDouble(style.stationPx);
    style.dashPx = spec[u"track_dash_px"][0].toDouble(style.dashPx);
    style.gapPx = spec[u"track_dash_px"][1].toDouble(style.gapPx);
    return style;
}

ViewChoice
ViewChoice::read(const QJsonObject& spec)
{
    const QString mode = spec[u"mode"].toString();
    ViewChoice view;
    view.asked = spec;
    view.mode = mode == u"earth"        ? Mode::Earth
                : mode == u"follow"     ? Mode::Follow
                : mode == u"instrument" ? Mode::Instrument
                : mode == u"orrery"     ? Mode::Orrery
                                        : Mode::Orbit;
    view.craft = static_cast<std::size_t>(std::max(0, spec[u"craft"].toInt()));
    view.item = spec[u"item"].toInt(-1);
    if (spec[u"axis"].isArray()) {
        view.axis = unit(readVector(spec[u"axis"]), view.axis);
    }
    return view;
}

// ------------------------------------------------------------------------------------------------ shapes

MissionScene::MissionScene()
{
    for (const QString& name : toggleNames()) {
        toggles_[name] = true;
    }
    sky_ = addSphere(kSkyRadius, 0.0, 48, 96, true);
    rim_ = newShape();
    std::vector<Vec3> ring;
    constexpr int kSides = 256;
    for (int k = 0; k <= kSides; ++k) {
        const double t = 2.0 * kPi * k / kSides;
        const Vec3 way{std::cos(t), std::sin(t), 0.0};
        ring.push_back(way * 0.97);
        ring.push_back(way * 1.06);
    }
    std::vector<std::uint32_t> corners;
    for (std::uint32_t k = 0; k < 2 * kSides; k += 2) {
        corners.insert(corners.end(), {k, k + 1, k + 2, k + 2, k + 1, k + 3});
    }
    putPoints(rim_, ring);
    changes_.push_back({rim_, Part::Position, 0, {}, std::move(corners)});
    arrowLine_ = newShape();
    putPoints(arrowLine_, {{0.0, 0.0, 0.0}, {1.0 - kHead, 0.0, 0.0}});
    arrowHead_ = newShape();
    const double slant = std::sqrt(kHead * kHead + kHeadWidth * kHeadWidth);
    putPoints(arrowHead_, coneTriangles({1.0, 0.0, 0.0}, {-1.0, 0.0, 0.0}, std::atan2(kHeadWidth, kHead) / kDegree,
                                        slant, 12));
    dot_ = newShape();
    putPoints(dot_, {Vec3{}});
}

void
MissionScene::put(int shape, Part part, std::vector<float> values, std::size_t first)
{
    changes_.push_back({shape, part, first, std::move(values), {}});
}

/// Points in two parts: single precision, and what it cut off.
void
MissionScene::putPoints(int shape, const std::vector<Vec3>& points, std::size_t first)
{
    std::vector<float> coarse, rest;
    coarse.reserve(3 * points.size());
    rest.reserve(3 * points.size());
    for (const Vec3& p : points) {
        push(coarse, p);
        const std::size_t k = coarse.size() - 3;
        push(rest, {p.x - coarse[k], p.y - coarse[k + 1], p.z - coarse[k + 2]});
    }
    put(shape, Part::Position, std::move(coarse), 3 * first);
    put(shape, Part::Remainder, std::move(rest), 3 * first);
}

/// A sphere by latitude and longitude. A body's picture has longitude -180 to 180 degrees from left to right; the
/// sky's has right ascension 0 h in the middle, increasing to the left, as seen from inside.
int
MissionScene::addSphere(double radius, double flattening, int rows, int columns, bool sky)
{
    const int shape = newShape();
    std::vector<Vec3> points;
    std::vector<float> normals, places;
    std::vector<std::uint32_t> corners;
    for (int i = 0; i <= rows; ++i) {
        const double latitude = -kPi / 2.0 + kPi * i / rows;
        for (int j = 0; j <= columns; ++j) {
            const double longitude = -kPi + 2.0 * kPi * j / columns;
            const Vec3 u = direction(latitude, longitude);
            points.push_back({radius * u.x, radius * u.y, radius * (1.0 - flattening) * u.z});
            push(normals, unit({u.x, u.y, u.z / (1.0 - flattening)}));
            const double across = longitude / (2.0 * kPi);
            places.push_back(static_cast<float>(sky ? 0.5 - across : 0.5 + across));
            places.push_back(static_cast<float>(i) / static_cast<float>(rows));
        }
    }
    for (int i = 0; i < rows; ++i) {
        for (int j = 0; j < columns; ++j) {
            const auto a = static_cast<std::uint32_t>(i * (columns + 1) + j), c = a + static_cast<std::uint32_t>(columns);
            corners.insert(corners.end(), {a, a + 1, c + 2, a, c + 2, c + 1});
        }
    }
    putPoints(shape, points);
    put(shape, Part::Normal, std::move(normals));
    put(shape, Part::Texture, std::move(places));
    changes_.push_back({shape, Part::Position, 0, {}, std::move(corners)});
    return shape;
}

void
MissionScene::addCraft(const CraftData& data)
{
    Craft craft;
    craft.model = newShape();
    put(craft.model, Part::Position, single(data.points.values));
    put(craft.model, Part::Normal, single(data.normals.values));
    craft.firstColour = single({data.colours.values.begin(),
                                data.colours.values.begin() + std::min<std::ptrdiff_t>(3, std::ssize(data.colours.values))});
    put(craft.model, Part::Colour, single(data.colours.values));
    craft.path = newShape();
    craft.flight = newShape();
    if (data_.earth && !data.track.empty()) {
        craft.track = newShape();
    }
    for (std::size_t k = 0; k < data.equipment.size(); ++k) {
        const Equipment& item = data.equipment[k];
        const auto add = [&](double half, const Vec3& axis, bool plume) {
            const Cone cone{newShape(), static_cast<int>(k), plume, item.sunSensor && !plume};
            putPoints(cone.shape, coneTriangles(item.at, unit(axis, kNorth), half, 0.45 * data.size, 32));
            craft.cones.push_back(cone);
        };
        if (item.fieldOfView >= 0.0) {
            add(item.fieldOfView / 2.0, item.boresight, false);
        }
        if (item.plume >= 0.0) {
            add(item.plume, -item.boresight, true);
        }
    }
    // The triangles between those that a drive or a joint moves.
    std::vector<std::pair<int, int>> driven;
    for (const ArrayDrive& drive : data.drives) {
        driven.insert(driven.end(), drive.runs.begin(), drive.runs.end());
    }
    std::sort(driven.begin(), driven.end());
    int from = 0;
    for (const auto& [start, stop] : driven) {
        if (start > from) {
            craft.fixed.emplace_back(from, start);
        }
        from = std::max(from, stop);
    }
    const int all = static_cast<int>(data.points.values.size() / 9);
    if (from < all) {
        craft.fixed.emplace_back(from, all);
    }
    craft.turned.resize(data.drives.size());
    crafts_.push_back(std::move(craft));
}

void
MissionScene::load(MissionData data, bool keepCamera)
{
    const bool keep = keepCamera && loaded();
    for (const Craft& craft : crafts_) {
        dropped_.insert(dropped_.end(), {craft.model, craft.path, craft.flight, craft.track});
        for (const Cone& cone : craft.cones) {
            dropped_.push_back(cone.shape);
        }
        if (craft.elements) {
            dropped_.push_back(craft.elements->shape);
        }
    }
    for (const Ground& ground : grounds_) {
        dropped_.insert(dropped_.end(), {ground.outline, ground.area, ground.tail, ground.beam});
        for (const Ground::Piece& piece : ground.pieces) {
            dropped_.push_back(piece.shape);
        }
    }
    for (const Ring& ring : rings_) {
        dropped_.push_back(ring.shape);
    }
    for (const Link& link : links_) {
        dropped_.push_back(link.shape);
    }
    for (const Target& target : targets_) {
        if (target.shape != 0) {
            dropped_.push_back(target.shape);
        }
    }
    targets_.clear();
    dropped_.insert(dropped_.end(), orbits_.begin(), orbits_.end());
    dropped_.insert(dropped_.end(), {body_, moon_});
    crafts_.clear();
    grounds_.clear();
    rings_.clear();
    links_.clear();
    orbits_.clear();
    labels_.clear();
    temperatures_.reset();
    data_ = std::move(data);
    if (!data_.bodyTriangles.empty()) {
        body_ = newShape();
        put(body_, Part::Position, single(data_.bodyPoints.values));
        put(body_, Part::Normal, single(data_.bodyNormals.values));
        changes_.push_back({body_, Part::Position, 0, {}, data_.bodyTriangles});
    } else {
        body_ = data_.bodyRadius > 0.0 ? addSphere(data_.bodyRadius, data_.flattening, 96, 192, false) : 0;
    }
    moon_ = data_.moon.empty() ? 0 : addSphere(data_.moonRadius, 0.0, 32, 64, false);
    if (moon_ != 0) {
        labels_.push_back({Label::Kind::Moon, QStringLiteral("Moon"), 0, {}});
    }
    for (std::size_t k = 0; k < data_.stations.size(); ++k) {
        labels_.push_back({Label::Kind::Station, data_.stations[k].name, k, {}});
        for (std::size_t n = 0; n < data_.crafts.size(); ++n) {
            rings_.push_back({newShape()});
            links_.push_back({newShape()});
        }
    }
    for (std::size_t n = 0; n < data_.crafts.size(); ++n) {
        addCraft(data_.crafts[n]);
        labels_.push_back({Label::Kind::Craft, data_.crafts[n].name, n, {}});
        for (std::size_t k = 0; k < data_.crafts[n].looks.size(); ++k) {
            Ground& ground = grounds_.emplace_back();
            ground.craft = n;
            ground.look = k;
            ground.outline = newShape();
            ground.area = newShape();
            ground.tail = newShape();
            ground.beam = newShape();
        }
    }
    for (std::size_t k = 0; k < data_.planets.size(); ++k) {
        const Table& orbit = data_.planets[k].orbit;
        std::vector<Vec3> points;
        for (std::size_t i = 0; i < orbit.rows(); ++i) {
            points.push_back(orbit.vector(i));
        }
        orbits_.push_back(newShape());
        putPoints(orbits_.back(), points);
        labels_.push_back({Label::Kind::Planet, data_.planets[k].name, k, {}});
    }
    grow();
    if (frame_ >= data_.times.rows()) {
        frame_ = 0;
    }
    using Mode = ViewChoice::Mode;
    const bool valid = view_.mode == Mode::Orbit || (view_.mode == Mode::Earth && data_.earth) ||
                       (view_.mode == Mode::Orrery && !data_.planets.empty()) ||
                       (view_.atCraft() && view_.craft < data_.crafts.size());
    if (!valid) {
        view_ = {};
    }
    if (!keep || !valid) {
        resetView();
    }
}

void
MissionScene::append(const QJsonObject& more)
{
    data_.append(more);
    grow();
}

/// The lines' new points: of a scene just loaded, all of them.
void
MissionScene::grow()
{
    const auto lengthen = [this](int shape, const Table& rows, std::size_t& sent) {
        if (sent == rows.rows()) {
            return;
        }
        std::vector<Vec3> points;
        points.reserve(rows.rows() - sent);
        for (std::size_t i = sent; i < rows.rows(); ++i) {
            points.push_back(rows.vector(i));
        }
        putPoints(shape, points, sent);
        sent = rows.rows();
    };
    for (std::size_t n = 0; n < crafts_.size(); ++n) {
        lengthen(crafts_[n].path, data_.crafts[n].path, crafts_[n].pathSent);
        lengthen(crafts_[n].flight, data_.crafts[n].positions, crafts_[n].flightSent);
        if (crafts_[n].track != 0) {
            growTrack(crafts_[n], data_.crafts[n]);
        }
    }
}

/// The ground track on the body's surface, with points between its own at most a degree apart, so that no straight
/// piece cuts below the surface.
void
MissionScene::growTrack(Craft& craft, const CraftData& data)
{
    const std::size_t first = craft.trackPoint.empty() ? 0 : static_cast<std::size_t>(craft.trackPoint.back()) + 1;
    std::vector<Vec3> points;
    std::vector<float> along;
    Vec3 last = first == 0 ? Vec3{} : surfacePoint(data_, craft.lastTrack);
    const auto add = [&](const Vec3& u) {
        const Vec3 p = surfacePoint(data_, u);
        craft.trackLength += first + points.size() == 0 ? 0.0 : length(p - last);
        points.push_back(p);
        along.push_back(static_cast<float>(craft.trackLength));
        last = p;
    };
    for (std::size_t i = craft.trackSent; i < data.track.rows(); ++i) {
        const Vec3 u = direction(data.track.row(i)[0] * kDegree, data.track.row(i)[1] * kDegree);
        if (i > 0) {
            const double angle = std::acos(std::clamp(dot(craft.lastTrack, u), -1.0, 1.0));
            const int steps = static_cast<int>(std::ceil(angle / kDegree));
            for (int k = 1; k < steps; ++k) {
                add(unit(craft.lastTrack + (u - craft.lastTrack) * (static_cast<double>(k) / steps), u));
            }
        }
        craft.trackPoint.push_back(static_cast<int>(first + points.size()));
        add(u);
        craft.lastTrack = u;
    }
    craft.trackSent = data.track.rows();
    if (!points.empty()) {
        putPoints(craft.track, points, first);
        put(craft.track, Part::Along, std::move(along), first);
    }
}

// ------------------------------------------------------------------------------------------------ choices

void
MissionScene::setFrame(std::size_t frame)
{
    if (loaded()) {
        frame_ = std::min(frame, data_.times.rows() - 1);
    }
}

bool
MissionScene::setToggle(const QString& name, bool on)
{
    if (!toggles_.contains(name)) {
        return false;
    }
    toggles_[name] = on;
    return true;
}

void
MissionScene::setView(const ViewChoice& view)
{
    view_ = view;
    if (view_.atCraft() && view_.craft >= data_.crafts.size()) {
        view_ = {};
    }
    resetView();
}

void
MissionScene::resetView()
{
    if (!loaded()) {
        return;
    }
    using Mode = ViewChoice::Mode;
    camera_ = {};
    const double lens = std::tan(camera_.fieldOfView * kDegree / 2.0);
    if (view_.mode == Mode::Orbit || view_.mode == Mode::Earth) {
        // Whole orbit looks from three quarters towards the Sun and a little from the north, so that the body is
        // seen mostly lit.
        Vec3 from = kOrbitView;
        if (!data_.sun.empty()) {
            const Vec3 sun = data_.sun.vector(frame_);
            from = unit(sun * 0.75 + unit(cross(kNorth, sun), {1.0, 0.0, 0.0}) * 0.6 + kNorth * 0.35, kOrbitView);
        }
        const double distance = data_.extent / lens * 1.1;
        camera_.position = from * distance;
        camera_.nearestZoom = std::max(data_.bodyRadius * 1.02, 1.0e-3);
        camera_.farthestZoom = distance * 20.0;
    } else if (view_.mode == Mode::Follow) {
        const CraftData& craft = data_.crafts[view_.craft];
        camera_.up = unit(craft.positions.vector(frame_), kNorth);
        const Vec3 back = -unit(craft.velocities.vector(frame_), unit({1.0, 1.0, 0.0}));
        camera_.position = back * (2.6 * craft.size) + camera_.up * (1.1 * craft.size);
        camera_.nearestZoom = 0.3 * craft.size;
        camera_.farthestZoom = 1.0e6;
    } else if (view_.mode == Mode::Orrery) { // from the ecliptic's north, a little to the side
        camera_.up = {0.0, -std::sin(kObliquity), std::cos(kObliquity)};
        const double distance = data_.orreryExtent / lens * 1.1;
        camera_.position = unit(camera_.up * 0.85 + Vec3{0.0, -0.5, 0.0}) * distance;
        camera_.nearestZoom = 1.0e5;
        camera_.farthestZoom = distance * 20.0;
        camera_.farthest = 1.0e11;
    } else {
        camera_.held = true;
        camera_.fieldOfView = 60.0;
        const std::vector<Equipment>& items = data_.crafts[view_.craft].equipment;
        if (view_.item >= 0 && view_.item < static_cast<int>(items.size())) {
            const double wide = items[static_cast<std::size_t>(view_.item)].fieldOfView;
            camera_.fieldOfView = wide > 0.0 ? std::clamp(wide, 1.0, kWidestLens) : 60.0;
        }
    }
    lastRotation_ = rotation();
}

/// The camera just outside the model, along a body axis, or a little in front of an instrument.
void
MissionScene::placeInstrument()
{
    const CraftData& craft = data_.crafts[view_.craft];
    const Turn turn = craft.attitudes.bodyTurn(frame_);
    Vec3 look = view_.axis, at;
    if (view_.item >= 0 && view_.item < static_cast<int>(craft.equipment.size())) {
        const Equipment& item = craft.equipment[static_cast<std::size_t>(view_.item)];
        look = unit(item.boresight, look);
        at = item.at + look * (0.02 * craft.size);
    } else {
        double reach = 0.0;
        for (std::size_t i = 0; i < craft.points.rows(); ++i) {
            reach = std::max(reach, dot(craft.points.vector(i), look));
        }
        at = look * (reach + 0.02 * craft.size);
    }
    const Vec3 reference = std::abs(look.z) < 0.9 ? kNorth : Vec3{1.0, 0.0, 0.0};
    camera_.position = turn * at;
    camera_.target = camera_.position + turn * look * craft.size;
    camera_.up = turn * unit(reference - look * dot(reference, look));
}

bool
MissionScene::setTemperatures(const QJsonObject& spec)
{
    temperatures_.reset();
    const auto n = static_cast<std::size_t>(spec[u"craft"].toInt(-1));
    if (!spec.isEmpty() && n < crafts_.size()) {
        Temperatures& t = temperatures_.emplace();
        t.craft = n;
        t.name = spec[u"case"].toString();
        for (const double node : readNumbers(spec[u"triangles"])) {
            t.node.push_back(static_cast<int>(node));
        }
        for (const QJsonValue frame : spec[u"colours"].toArray()) {
            t.colours.push_back(readNumbers(frame));
        }
        const Vec3 none = readVector(spec[u"none"]);
        t.none = linear(QColor(static_cast<int>(none.x), static_cast<int>(none.y), static_cast<int>(none.z)));
    }
    const QJsonObject field = temperatures_ ? spec[u"field"].toObject() : QJsonObject();
    for (std::size_t k = 0; k < crafts_.size(); ++k) {
        Craft& craft = crafts_[k];
        craft.painted = -2; // painted again for the next picture
        if (craft.elements) {
            dropped_.push_back(craft.elements->shape);
            craft.elements.reset();
        }
        if (k != n || field.isEmpty()) {
            continue;
        }
        Elements& elements = craft.elements.emplace();
        elements.shape = newShape();
        put(elements.shape, Part::Position, single(readNumbers(field[u"p"])));
        put(elements.shape, Part::Normal, single(readNumbers(field[u"n"])));
        const std::vector<double> element = readNumbers(field[u"triangle_element"]);
        const std::vector<double> column = readNumbers(field[u"element_column"]);
        for (const double index : element) {
            elements.column.push_back(static_cast<int>(column.at(static_cast<std::size_t>(index))));
        }
        elements.bands = QByteArray::fromBase64(field[u"bands"].toString().toLatin1());
        for (const QJsonValue colour : field[u"palette"].toArray()) {
            elements.palette.push_back(linear(QColor(colour[0].toInt(), colour[1].toInt(), colour[2].toInt())));
        }
        elements.samples = readNumbers(field[u"samples"]);
        elements.columns = static_cast<std::size_t>(field[u"columns"].toInt());
    }
    return temperatures_.has_value();
}

// ------------------------------------------------------------------------------------------------ a frame

void
MissionScene::paint(std::size_t n)
{
    Craft& craft = crafts_[n];
    if (craft.elements) {
        paintElements(*craft.elements);
        return;
    }
    const bool warm = temperatures_ && temperatures_->craft == n && !temperatures_->colours.empty();
    const long wanted = warm ? static_cast<long>(std::min(frame_, temperatures_->colours.size() - 1)) : -1;
    if (craft.painted == wanted) {
        return;
    }
    if (!warm) {
        std::vector<float> colours = single(data_.crafts[n].colours.values);
        craft.firstColour.assign(colours.begin(), colours.begin() + std::min<std::ptrdiff_t>(3, std::ssize(colours)));
        put(craft.model, Part::Colour, std::move(colours));
    } else {
        const std::vector<double>& row = temperatures_->colours[static_cast<std::size_t>(wanted)];
        std::vector<std::array<float, 4>> nodes;
        for (std::size_t k = 0; k + 2 < row.size(); k += 3) {
            nodes.push_back(
              linear(QColor(static_cast<int>(row[k]), static_cast<int>(row[k + 1]), static_cast<int>(row[k + 2]))));
        }
        std::vector<float> colours;
        colours.reserve(9 * temperatures_->node.size());
        for (const int node : temperatures_->node) {
            const std::array<float, 4>& c = node < 0 ? temperatures_->none : nodes.at(static_cast<std::size_t>(node));
            for (int corner = 0; corner < 3; ++corner) {
                colours.insert(colours.end(), {c[0], c[1], c[2]});
            }
        }
        craft.firstColour.assign(colours.begin(), colours.begin() + std::min<std::ptrdiff_t>(3, std::ssize(colours)));
        put(craft.model, Part::Colour, std::move(colours));
    }
    craft.painted = wanted;
}

void
MissionScene::paintElements(Elements& elements)
{
    if (elements.samples.empty() || elements.palette.empty()) {
        return;
    }
    const long sample = static_cast<long>(elements.samples[std::min(frame_, elements.samples.size() - 1)]);
    if (sample == elements.painted) {
        return;
    }
    const std::size_t start = static_cast<std::size_t>(sample) * elements.columns;
    std::vector<float> colours;
    colours.reserve(9 * elements.column.size());
    for (const int column : elements.column) {
        std::size_t entry = elements.palette.size() - 1; // no node
        if (column >= 0) {
            const std::size_t at = start + static_cast<std::size_t>(column);
            entry = std::min<std::size_t>(entry, static_cast<unsigned char>(elements.bands.at(static_cast<int>(at))));
        }
        const std::array<float, 4>& c = elements.palette[entry];
        for (int corner = 0; corner < 3; ++corner) {
            colours.insert(colours.end(), {c[0], c[1], c[2]});
        }
    }
    elements.firstColour.assign(colours.begin(), colours.begin() + std::min<std::ptrdiff_t>(3, std::ssize(colours)));
    put(elements.shape, Part::Colour, std::move(colours));
    elements.painted = sample;
}

/// What the camera is placed around: the spacecraft it goes with, the Sun, or the body's centre.
Vec3
MissionScene::origin() const
{
    if (view_.atCraft()) {
        return data_.crafts[view_.craft].positions.vector(frame_);
    }
    if (view_.mode == ViewChoice::Mode::Orrery && !data_.bodyFromSun.empty()) {
        return -data_.bodyFromSun.vector(frame_);
    }
    return {};
}

/// How the body is turned, as it is drawn.
Turn
MissionScene::bodyTurn() const
{
    return data_.bodyAxes.empty() ? Turn::about(kNorth, rotation()) : data_.bodyAxes.bodyTurn(frame_);
}

double
MissionScene::rotation() const
{
    return data_.rotation.empty() ? 0.0 : data_.rotation.number(frame_);
}

/// In the views of a whole orbit a spacecraft is drawn larger than it is, or nobody would see it.
double
MissionScene::craftScale(const CraftData& craft) const
{
    return view_.atCraft() ? 1.0 : std::max(1.0, data_.orbitFraction * data_.extent / craft.size);
}

Vec3
MissionScene::stationPlace(const StationData& station) const
{
    return Turn::about(kNorth, rotation()) * station.at;
}

Item
MissionScene::line(int shape, const QColor& colour, double opacity, const Place& place) const
{
    Item item;
    item.shape = shape;
    item.form = Form::Line;
    item.place = place;
    item.colour = linear(colour, opacity);
    item.solid = opacity >= 1.0;
    return item;
}

/// The same in a width on the screen [px], for what the eye is to follow: the orbits, the ground tracks and the arrows.
Item
MissionScene::wideLine(int shape, const QColor& colour, double opacity, double width, const Place& place) const
{
    Item item = line(shape, colour, opacity, place);
    item.shade = Shade::Wide;
    item.sizePx = width;
    return item;
}

void
MissionScene::drawArrow(Scene& scene, const Place& place, const Vec3& to, double size, const QColor& colour,
                        double opacity) const
{
    const Place along{place.at, place.turn * Turn::alongX(to), place.scale * size};
    scene.items.push_back(wideLine(arrowLine_, colour, opacity, style_.arrowPx, along));
    Item head;
    head.shape = arrowHead_;
    head.place = along;
    head.colour = linear(colour);
    scene.items.push_back(head);
}

void
MissionScene::drawBody(Scene& scene, bool reduced, const Vec3& light)
{
    const bool orrery = view_.mode == ViewChoice::Mode::Orrery;
    if (toggles_[QStringLiteral("stars")]) {
        Item sky;
        sky.shape = sky_;
        sky.shade = Shade::Sky;
        sky.place.at = scene.origin + camera_.position;
        sky.picture = Picture::Stars;
        scene.items.push_back(sky);
    }
    if (body_ != 0) {
        Item body;
        body.shape = body_;
        body.shade = data_.bodyName == u"Sun" ? Shade::Plain : Shade::Matt;
        body.place.turn = bodyTurn();
        body.picture = data_.bodyPicture.isEmpty() ? Picture::None : Picture::Body;
        body.colour = !data_.bodyPicture.isEmpty() ? linear(Qt::white) : linear(data_.bodyName == u"Sun" ? style_.sun : style_.plain);
        scene.items.push_back(body);
    }
    if (moon_ != 0) {
        Item moon;
        moon.shape = moon_;
        moon.shade = Shade::Matt;
        moon.place.at = data_.moon.vector(frame_);
        moon.colour = linear(style_.plain);
        scene.items.push_back(moon);
    }
    // The rim: a ring around the outline as the camera sees it, the circle where the lines of sight touch the sphere,
    // R^2/d from its centre towards the camera and of radius R sqrt(1 - R^2/d^2).
    const Vec3 eye = scene.origin + camera_.position;
    const double away = length(eye), radius = data_.bodyRadius;
    rimShown_ = data_.earth && !reduced && away > radius * 1.001;
    if (rimShown_) {
        Item rim;
        rim.shape = rim_;
        rim.shade = Shade::Rim;
        rim.place = {eye * (radius * radius / (away * away)), camera_.axes(),
                     radius * std::sqrt(1.0 - radius * radius / (away * away))};
        rim.colour = linear(style_.atmosphere);
        scene.items.push_back(rim);
    }
    if (!data_.sun.empty() && !orrery) {
        Item sun;
        sun.shade = Shade::Glow;
        sun.place.at = eye + light * kSunAway;
        sun.colour = linear(style_.sun);
        sun.sizePx = style_.sunPx;
        scene.items.push_back(sun);
    }
}

void
MissionScene::drawCraft(Scene& scene, std::size_t n, std::vector<Item>& clear)
{
    const CraftData& data = data_.crafts[n];
    Craft& craft = crafts_[n];
    const QColor colour = style_.crafts[n % style_.crafts.size()];
    const auto on = [this](const char* name) { return toggles_.value(QLatin1String(name)); };
    const Vec3 at = data.positions.vector(frame_);
    if (on("paths")) {
        clear.push_back(wideLine(craft.path, colour, style_.pathOpacity, style_.orbitPx));
    }
    if (on("trails")) {
        const auto frames = static_cast<double>(data_.times.rows());
        const int trail = data_.trailFrames > 0 ? data_.trailFrames
                                                : std::max(2, static_cast<int>(std::lround(kTrailPart * frames)) + 1);
        Item item = wideLine(craft.flight, colour, 1.0, style_.orbitPx);
        item.first = std::max(0, static_cast<int>(frame_) - trail + 1);
        item.count = static_cast<int>(frame_) - item.first + 1;
        scene.items.push_back(item);
    }
    if (craft.track != 0) { // solid as far as it has flown, dashed where it is still to fly
        const std::vector<double>& times = data.trackTimes.values;
        const std::size_t flown =
          times.empty() ? craft.trackPoint.size()
                        : std::min<std::size_t>(craft.trackPoint.size(),
                                                static_cast<std::size_t>(std::distance(
                                                  times.begin(), std::upper_bound(times.begin(), times.end(),
                                                                                  data_.times.number(frame_)))));
        const int split = flown > 0 ? craft.trackPoint[flown - 1] : 0;
        const int all = craft.trackPoint.empty() ? 0 : craft.trackPoint.back() + 1;
        craft.trackSplit = {flown > 0 ? split + 1 : 0, std::max(0, all - split)};
        if (on("groundTrack")) {
            const QColor& ground = style_.tracks[n % style_.tracks.size()];
            const Place turned{{}, Turn::about(kNorth, rotation())};
            Item past = wideLine(craft.track, ground, style_.trackOpacity, style_.trackPx, turned);
            past.before = kBeforeGround;
            past.count = craft.trackSplit.first;
            Item future = wideLine(craft.track, ground, style_.futureTrackOpacity, style_.trackPx, turned);
            future.before = kBeforeGround;
            future.first = split;
            future.count = craft.trackSplit.second;
            future.dash = style_.dashPx * kmPerPx_;
            future.gap = style_.gapPx * kmPerPx_;
            clear.insert(clear.end(), {past, future});
        }
    }
    for (std::size_t k = 0; k < data.drives.size(); ++k) {
        const ArrayDrive& drive = data.drives[k];
        craft.turned[k] = {frame_ < drive.angles.rows() ? drive.angles.number(frame_) : drive.startAngle,
                           !drive.tips                          ? 0.0
                           : frame_ < drive.tipAngles.rows() ? drive.tipAngles.number(frame_)
                                                                : drive.startTip};
    }
    if (view_.mode == ViewChoice::Mode::Orrery) {
        return; // around the Sun, its name marks the spacecraft
    }
    paint(n);
    const Place body{at, data.attitudes.bodyTurn(frame_), craftScale(data)};
    // The model in pieces: what is fixed to the body, each solar array as its drive turns it about its axis
    // through the hinge, tipped about its hinge line first (decision SAD-11, engine.scene3d.turned_vertices), and
    // each segment of an arm or a boom where its joints put it (decision MB-37).
    const auto model = [&](std::vector<Item>& into, const Place& place, Item item) {
        item.shape = craft.model;
        const auto piece = [&](const Place& where, int from, int to) {
            item.place = where;
            item.first = 3 * from;
            item.count = 3 * (to - from);
            into.push_back(item);
        };
        for (const auto& [from, to] : craft.fixed) {
            piece(place, from, to);
        }
        for (std::size_t k = 0; k < data.drives.size(); ++k) {
            const ArrayDrive& drive = data.drives[k];
            const Turn turn = Turn::about(drive.axis, craft.turned[k].first * kDegree) *
                              Turn::about(drive.tipAxis, craft.turned[k].second * kDegree);
            const Place turned =
              place * (drive.poses.empty() ? Place{drive.hinge - turn * drive.hinge, turn} : drive.poses.pose(frame_));
            for (const auto& [from, to] : drive.runs) {
                piece(turned, from, to);
            }
        }
    };
    Item skin;
    skin.shade = Shade::Shiny;
    skin.ownColours = true;
    skin.sunlight = data.sunlight.empty() ? 1.0 : data.sunlight.number(frame_);
    if (craft.elements) {
        skin.shape = craft.elements->shape;
        skin.place = body;
        scene.items.push_back(skin);
    } else {
        model(scene.items, body, skin);
    }
    const bool from = view_.mode == ViewChoice::Mode::Instrument && view_.craft == n; // seen from it: no arrows
    if (on("axes") && !from) {
        for (std::size_t k = 0; k < 3; ++k) {
            const Vec3 axis{k == 0 ? 1.0 : 0.0, k == 1 ? 1.0 : 0.0, k == 2 ? 1.0 : 0.0};
            drawArrow(scene, body, axis, 1.2 * data.size, style_.axes[k]);
        }
    }
    for (const Cone& cone : craft.cones) {
        if (!on(cone.toggle()) || (from && view_.item == cone.item && !cone.plume)) {
            continue;
        }
        Item item;
        item.shape = cone.shape;
        item.place = body;
        item.colour = linear(cone.plume ? style_.plume : style_.fieldOfView, style_.coneOpacity);
        item.solid = false;
        clear.push_back(item);
    }
    const Place heading{at, {}, body.scale};
    if (on("headings") && !from) {
        if (!data_.sun.empty()) {
            drawArrow(scene, heading, unit(data_.sun.vector(frame_), kNorth), 1.6 * data.size, style_.sun);
        }
        drawArrow(scene, heading, unit(-at, kNorth), 1.6 * data.size, style_.nadir);
        const Vec3 way = data.velocities.vector(frame_);
        if (length(way) > 0.0) {
            drawArrow(scene, heading, unit(way), 1.6 * data.size, style_.velocity);
        }
    }
    // What the flight software believes (42 review I42-19): a faint outline of the body at its estimated attitude,
    // and its estimated direction to the Sun, drawn from the true body.
    if (on("estimates") && !from) {
        if (!data.believed.empty()) {
            Item ghost;
            ghost.form = Form::Edges;
            ghost.colour = linear(colour, 0.35);
            ghost.solid = false;
            model(clear, {at, data.believed.bodyTurn(frame_), body.scale}, ghost);
        }
        if (!data.estimatedSun.empty()) {
            const Vec3 sun = data.estimatedSun.vector(frame_);
            if (length(sun) > 0.0) {
                drawArrow(scene, heading, unit(body.turn * sun), 1.3 * data.size, style_.sun, 0.55);
            }
        }
    }
}

/// The labels of the targets, after another run or other targets.
void
MissionScene::nameTargets()
{
    std::erase_if(labels_, [](const Label& label) { return label.kind == Label::Kind::Target; });
    for (std::size_t k = 0; k < targets_.size(); ++k) {
        Label label{Label::Kind::Target, targets_[k].name, k, {}};
        label.picked = targets_[k].picked;
        labels_.push_back(label);
    }
}

void
MissionScene::setTargets(const QJsonObject& spec)
{
    for (const Target& target : targets_) {
        if (target.shape != 0) {
            dropped_.push_back(target.shape);
        }
    }
    targets_.clear();
    for (const QJsonValue& given : spec[u"targets"].toArray()) {
        Target& target = targets_.emplace_back();
        target.at = readVector(given[u"p"]);
        target.name = given[u"name"].toString();
        target.picked = given[u"picked"].toBool();
        std::vector<Vec3> corners;
        for (const QJsonValue& corner : given[u"corners"].toArray()) {
            corners.push_back(readVector(corner));
        }
        if (corners.size() > 2 && data_.bodyRadius > 0.0) {
            std::vector<Vec3> edge = dense(corners, data_.ellipsoid());
            std::transform(edge.begin(), edge.end(), edge.begin(), raised);
            target.shape = newShape();
            putPoints(target.shape, edge);
        }
        for (const QJsonValue& view : given[u"views"].toArray()) {
            target.views.push_back({view[0].toDouble(), view[1].toDouble()});
        }
    }
    nameTargets();
}

/// Which targets are in view at the frame, or were on the way to it from the one before, and the edges of the areas.
void
MissionScene::drawTargets(std::vector<Item>& clear)
{
    const double now = data_.times.number(frame_);
    const double before = frame_ > 0 ? data_.times.number(frame_ - 1) : now;
    const Place turned{{}, bodyTurn()};
    for (Label& label : labels_) {
        if (label.kind != Label::Kind::Target) {
            continue;
        }
        const Target& target = targets_[label.index];
        label.contact = label.covered = false;
        for (const Target::View& view : target.views) {
            label.covered = label.covered || view.start <= now;
            label.contact = label.contact || (view.start <= now && (view.end >= now || view.end > before));
        }
        if (target.shape != 0 && toggles_[QStringLiteral("targets")] && view_.mode != ViewChoice::Mode::Orrery) {
            Item item = line(target.shape, label.contact ? style_.link : style_.station, 0.9, turned);
            item.form = Form::Loop;
            clear.push_back(item);
        }
    }
}

/// The circle on the surface inside which a station sees a spacecraft at its altitude.
void
MissionScene::placeRing(Ring& ring, const StationData& station, double angle)
{
    const Vec3 u = unit(station.at, kNorth);
    const Vec3 e = unit(cross(std::abs(u.z) < 0.999 ? kNorth : Vec3{1.0, 0.0, 0.0}, u)), f = cross(u, e);
    std::vector<Vec3> points;
    for (int i = 0; i < kRingPoints; ++i) {
        const double t = 2.0 * kPi * i / kRingPoints;
        points.push_back(surfacePoint(data_, u * std::cos(angle * kDegree) +
                                               (e * std::cos(t) + f * std::sin(t)) * std::sin(angle * kDegree)));
    }
    putPoints(ring.shape, points);
    ring.angle = angle;
}

void
MissionScene::drawStations(std::vector<Item>& clear)
{
    const bool on = toggles_[QStringLiteral("stations")];
    const Place turned{{}, Turn::about(kNorth, rotation())};
    for (std::size_t k = 0; k < data_.stations.size(); ++k) {
        const StationData& station = data_.stations[k];
        for (std::size_t n = 0; n < data_.crafts.size(); ++n) {
            const CraftData& craft = data_.crafts[n];
            Ring& ring = rings_[k * data_.crafts.size() + n];
            Link& link = links_[k * data_.crafts.size() + n];
            const bool sees = !station.visible[n].empty() && station.visible[n].number(frame_) != 0.0;
            const double angle = !on || craft.altitudes.empty()
                                   ? 0.0
                                   : visibilityAngle(data_.bodyRadius, craft.altitudes.number(frame_),
                                                     station.leastElevation);
            ring.visible = angle > 0.0;
            ring.contact = sees;
            if (ring.visible) {
                if (std::abs(angle - ring.angle) > kRingStep) {
                    placeRing(ring, station, angle);
                }
                Item item = line(ring.shape, sees ? style_.link : style_.station,
                                 sees ? style_.ringContactOpacity : style_.ringOpacity, turned);
                item.form = Form::Loop;
                clear.push_back(item);
            }
            link.visible = on && sees;
            if (link.visible) {
                putPoints(link.shape, {stationPlace(station), craft.positions.vector(frame_)});
                clear.push_back(line(link.shape, style_.link, 0.9));
            }
        }
    }
}

/// The strip's triangles of the frames that are new, in pieces of a size that the graphics card takes well.
void
MissionScene::growStrip(Ground& ground)
{
    if (ground.strip.frames() == data_.times.rows()) {
        return;
    }
    const CraftData& craft = data_.crafts[ground.craft];
    const std::vector<Vec3> made = ground.strip.grow(data_, craft, craft.looks[ground.look]);
    for (std::size_t done = 0; done < made.size();) {
        if (ground.pieces.empty() || ground.pieces.back().count == kStripPiece) {
            const std::size_t first = ground.pieces.empty() ? 0 : ground.pieces.back().first + kStripPiece;
            ground.pieces.push_back({newShape(), first, 0});
        }
        Ground::Piece& piece = ground.pieces.back();
        const std::size_t count = std::min(kStripPiece - piece.count, made.size() - done);
        std::vector<float> values;
        values.reserve(3 * count);
        for (std::size_t i = done; i < done + count; ++i) {
            push(values, raised(made[i]));
        }
        put(piece.shape, Part::Position, std::move(values), 3 * piece.count);
        piece.count += count;
        done += count;
    }
    if (ground.pieces.size() > kStripPieces) {
        const auto old = ground.pieces.begin() + std::ssize(ground.pieces) - static_cast<std::ptrdiff_t>(kStripPieces);
        std::for_each(ground.pieces.begin(), old, [this](const Ground::Piece& piece) { dropped_.push_back(piece.shape); });
        ground.pieces.erase(ground.pieces.begin(), old);
    }
}

/// What the cameras see of the ground now, and what they have covered (decisions FOV-1 to FOV-4).
void
MissionScene::drawGround(std::vector<Item>& clear)
{
    const bool outlines = toggles_[QStringLiteral("footprints")], strips = toggles_[QStringLiteral("strips")];
    const Place turned{{}, bodyTurn()};
    const Ellipsoid body = data_.ellipsoid();
    std::vector<Item> edges;
    int layer = 0;
    for (Ground& ground : grounds_) {
        layer = layer % 255 + 1;
        ground.edge.clear();
        ground.drawn = 0;
        if ((!outlines && !strips) || view_.mode == ViewChoice::Mode::Orrery) {
            continue;
        }
        const CraftData& craft = data_.crafts[ground.craft];
        const GroundLook& look = craft.looks[ground.look];
        const QColor& colour = style_.tracks[ground.craft % style_.tracks.size()];
        const std::optional<Standpoint> now = standpoint(data_, craft, frame_);
        if (now) {
            ground.edge = groundOutline(look, *now, body);
        }
        const auto area = [&](int shape, double opacity) {
            Item item;
            item.shape = shape;
            item.place = turned;
            item.colour = linear(colour, opacity);
            item.solid = false;
            return item;
        };
        const auto show = [&](int shape, std::vector<Vec3> triangles, double opacity, int number) {
            for (Vec3& p : triangles) {
                p = raised(p);
            }
            const auto corners = static_cast<int>(triangles.size());
            putPoints(shape, triangles);
            Item item = area(shape, opacity);
            item.count = corners; // the shape keeps what a larger one had
            item.layer = number;
            clear.push_back(item);
        };
        if (strips) {
            growStrip(ground);
            const std::size_t corners = ground.strip.corners(frame_);
            ground.drawn = corners;
            for (const Ground::Piece& piece : ground.pieces) {
                if (piece.first < corners) {
                    Item item = area(piece.shape, style_.stripOpacity);
                    item.count = static_cast<int>(std::min(piece.count, corners - piece.first));
                    item.layer = layer;
                    clear.push_back(item);
                }
            }
            std::vector<Vec3> tail; // from the strip's last outline to the one of now
            addSwept(tail, ground.strip.end(frame_, look, body), ground.edge, body);
            if (!tail.empty()) {
                show(ground.tail, std::move(tail), style_.stripOpacity, layer);
            }
        }
        if (outlines && !ground.edge.empty()) {
            show(ground.area, filled(ground.edge, body), style_.footprintOpacity, 0);
            Strokes strokes;
            const std::array<float, 4> tint = linear(colour);
            const std::vector<Vec3> edge = dense(ground.edge, body);
            for (std::size_t k = 0; k < edge.size(); ++k) {
                strokes.line(raised(edge[k]), raised(edge[(k + 1) % edge.size()]), 0.0, tint);
            }
            put(ground.outline, Part::Position, std::move(strokes.position));
            put(ground.outline, Part::Normal, std::move(strokes.normal));
            put(ground.outline, Part::Texture, std::move(strokes.texture));
            changes_.push_back({ground.outline, Part::Position, 0, {}, std::move(strokes.triangles)});
            Item item = area(ground.outline, 1.0);
            item.shade = Shade::Stroke;
            item.sizePx = style_.footprintPx;
            edges.push_back(item);
            if (view_.mode != ViewChoice::Mode::Instrument || view_.craft != ground.craft) { // from the spacecraft down
                const Vec3 eye = turned.inside(craft.positions.vector(frame_));
                std::vector<Vec3> sides;
                for (std::size_t k = 0; k < ground.edge.size(); ++k) {
                    sides.insert(sides.end(), {eye, raised(ground.edge[k]), raised(ground.edge[(k + 1) % ground.edge.size()])});
                }
                putPoints(ground.beam, sides);
                clear.push_back(area(ground.beam, style_.beamOpacity));
            }
        }
    }
    clear.insert(clear.end(), edges.begin(), edges.end());
}

void
MissionScene::drawOrrery(Scene& scene, std::vector<Item>& clear)
{
    if (view_.mode != ViewChoice::Mode::Orrery) {
        return;
    }
    const Place sun{scene.origin, {}};
    for (const int orbit : orbits_) {
        clear.push_back(line(orbit, style_.plain, 0.55, sun));
    }
    Item dot;
    dot.shape = dot_;
    dot.shade = Shade::Dots;
    dot.form = Form::Points;
    dot.place = sun;
    dot.colour = linear(style_.sun);
    dot.sizePx = kSunDotPx;
    clear.push_back(dot);
    dot.colour = linear(style_.plain);
    dot.sizePx = kPlanetPx;
    for (const PlanetData& planet : data_.planets) {
        dot.place.at = scene.origin + planet.positions.vector(frame_);
        clear.push_back(dot);
    }
}

Scene
MissionScene::scene(QSize size, double ratio, bool reduced)
{
    Scene scene;
    reduced_ = reduced;
    scene.pixels = size;
    scene.background = style_.space;
    scene.number = ++number_;
    if (loaded()) {
        const double turned = rotation();
        if (view_.mode == ViewChoice::Mode::Earth) { // the camera turns with the Earth
            const Turn turn = Turn::about(kNorth, turned - lastRotation_);
            camera_.position = turn * camera_.position;
            camera_.target = turn * camera_.target;
        } else if (view_.mode == ViewChoice::Mode::Instrument) {
            placeInstrument();
        }
        lastRotation_ = turned;
        scene.origin = origin();
        const Vec3 eye = scene.origin + camera_.position;
        viewHeight_ = std::max(1.0, size.height() / std::max(ratio, 1.0e-6));
        kmPerPx_ = 2.0 * std::max(1.0, length(eye) - data_.bodyRadius) *
                   std::tan(camera_.fieldOfView * kDegree / 2.0) / viewHeight_;
        scene.light = data_.sun.empty() ? unit(camera_.position, kNorth) : unit(data_.sun.vector(frame_), kNorth);
        std::vector<Item> clear;
        drawBody(scene, reduced, scene.light);
        drawGround(clear);
        for (std::size_t n = 0; n < crafts_.size(); ++n) {
            drawCraft(scene, n, clear);
        }
        drawStations(clear);
        drawTargets(clear);
        drawOrrery(scene, clear);
        // What is seen through is drawn over what is solid.
        scene.items.insert(scene.items.end(), clear.begin(), clear.end());
        for (Item& item : scene.items) {
            item.sizePx *= ratio;
        }
        placeLabels(static_cast<double>(size.width()) / std::max(1, size.height()));
    }
    scene.camera = camera_;
    scene.changes = std::exchange(changes_, {});
    scene.dropped = std::exchange(dropped_, {});
    return scene;
}

void
MissionScene::placeLabels(double aspect)
{
    using Mode = ViewChoice::Mode;
    using Kind = Label::Kind;
    const Vec3 eye = origin() + camera_.position;
    const Turn view = camera_.axes().back();
    const double lens = 1.0 / std::tan(camera_.fieldOfView * kDegree / 2.0);
    const bool orrery = view_.mode == Mode::Orrery;
    const bool names = toggles_[QStringLiteral("labels")], stations = toggles_[QStringLiteral("stations")];
    const bool targets = toggles_[QStringLiteral("targets")];
    for (Label& label : labels_) {
        const bool station = label.kind == Kind::Station;
        const bool target = label.kind == Kind::Target;
        bool show = station ? stations : target ? targets && !orrery : names;
        show = show && !(label.kind == Kind::Craft && view_.atCraft() && view_.craft == label.index);
        show = show && (label.kind == Kind::Craft || (label.kind == Kind::Planet) == orrery || target);
        Vec3 at;
        if (station) {
            const StationData& data = data_.stations[label.index];
            at = stationPlace(data);
            label.contact = std::any_of(data.visible.begin(), data.visible.end(), [this](const Table& seen) {
                return !seen.empty() && seen.number(frame_) != 0.0;
            });
        } else if (target) {
            at = bodyTurn() * targets_[label.index].at;
        } else if (label.kind == Kind::Craft) {
            at = data_.crafts[label.index].positions.vector(frame_);
        } else if (label.kind == Kind::Moon) {
            at = data_.moon.vector(frame_);
        } else {
            at = origin() + data_.planets[label.index].positions.vector(frame_);
        }
        const Vec3 way = at - eye, seen = view * way;
        const double away = length(way), radius = data_.bodyRadius;
        const double b = dot(eye, unit(way)), c = dot(eye, eye) - radius * radius, under = b * b - c;
        if (station || target) { // a place on the ground: hidden from below its horizon (decision LBL-1)
            show = show && !(radius > 0.0 && dot(at, way) > 0.0);
        } else if (radius > 0.0 && under > 0.0) { // hidden behind the body?
            const double first = -b - std::sqrt(under);
            show = show && !(first > 0.0 && first < away * 0.999);
        }
        const double x = seen.x * lens / aspect / -seen.z, y = seen.y * lens / -seen.z;
        show = show && seen.z < 0.0 && std::abs(x) <= 1.05 && std::abs(y) <= 1.05;
        label.at = {(x + 1.0) / 2.0, (1.0 - y) / 2.0};
        label.glyph = (station || target) && show;
        label.shown = show && names && (!target || label.contact || label.picked); // no crowd of names
    }
}

QJsonObject
MissionScene::state() const
{
    const auto colourOf = [](const std::vector<float>& parts) {
        QJsonArray colour;
        for (const float part : parts) {
            colour.append(part);
        }
        return colour;
    };
    QJsonArray crafts, stations, rings, links, names, trackPoints, pathPoints, elements;
    const auto on = [this](const char* name) { return toggles_.value(QLatin1String(name)); };
    const bool orrery = view_.mode == ViewChoice::Mode::Orrery;
    for (std::size_t n = 0; loaded() && n < crafts_.size(); ++n) {
        const Craft& craft = crafts_[n];
        const CraftData& data = data_.crafts[n];
        const bool from = view_.mode == ViewChoice::Mode::Instrument && view_.craft == n;
        QJsonArray cones, turned, segments;
        for (const Cone& cone : craft.cones) {
            cones.append(on(cone.toggle()) && !(from && view_.item == cone.item && !cone.plume));
        }
        for (std::size_t k = 0; k < craft.turned.size(); ++k) {
            const auto& [angle, tip] = craft.turned[k];
            turned.append(QStringLiteral("%1 %2").arg(angle).arg(tip));
            if (const Table& poses = data.drives[k].poses; !poses.empty()) {
                segments.append(list(poses.pose(frame_) * Vec3{}));
            }
        }
        const Vec3 x{1.0, 0.0, 0.0};
        QJsonObject said{
          {QStringLiteral("world"), list(data.positions.vector(frame_) - origin())},
          {QStringLiteral("scale"), craftScale(data)},
          {QStringLiteral("axes"), on("axes") && !from},
          {QStringLiteral("xAxis"), list(data.attitudes.bodyTurn(frame_) * x)},
          {QStringLiteral("path"), on("paths")},
          {QStringLiteral("trail"), on("trails")},
          {QStringLiteral("headings"), on("headings") && !from},
          {QStringLiteral("visible"), !orrery},
          {QStringLiteral("sunlight"), data.sunlight.empty() ? QJsonValue() : QJsonValue(data.sunlight.number(frame_))},
          {QStringLiteral("cones"), cones},
          {QStringLiteral("turned"), turned},
          {QStringLiteral("segments"), segments}, // where the body's origin goes with each
          {QStringLiteral("trackSplit"), QJsonArray{craft.trackSplit.first, craft.trackSplit.second}},
          {QStringLiteral("colour"), style_.crafts.empty() ? QString() : style_.crafts[n % style_.crafts.size()].name()},
          {QStringLiteral("trackColour"), style_.tracks[n % style_.tracks.size()].name()},
          {QStringLiteral("painted"), craft.painted < 0 ? QJsonValue() : QJsonValue(static_cast<qint64>(craft.painted))},
        };
        said[u"ghost"] = data.believed.empty() ? QJsonValue() : QJsonValue(on("estimates") && !from);
        said[u"ghostX"] = data.believed.empty() ? QJsonValue() : QJsonValue(list(data.believed.bodyTurn(frame_) * x));
        said[u"estimatedSun"] = data.estimatedSun.empty()
                                  ? QJsonValue()
                                  : QJsonValue(on("estimates") && !from &&
                                               length(data.estimatedSun.vector(frame_)) > 0.0);
        said[u"track"] = craft.track == 0 ? QJsonValue() : QJsonValue(on("groundTrack"));
        said[u"trackFuture"] = said[u"track"];
        QJsonArray looks;
        for (const Ground& ground : grounds_) {
            if (ground.craft != n) {
                continue;
            }
            QJsonArray edge;
            for (const Vec3& p : ground.edge) {
                edge.append(list(p));
            }
            looks.append(QJsonObject{{QStringLiteral("name"), data.looks[ground.look].name},
                                     {QStringLiteral("outline"), edge}, // [km] fixed to the body
                                     {QStringLiteral("strip"), static_cast<qint64>(ground.drawn)}});
        }
        said[u"looks"] = looks;
        said[u"meshColour"] = colourOf(craft.firstColour);
        crafts.append(said);
        trackPoints.append(data.track.empty() ? QJsonValue() : QJsonValue(static_cast<qint64>(data.track.rows())));
        pathPoints.append(static_cast<qint64>(craft.pathSent));
        elements.append(!craft.elements
                          ? QJsonValue()
                          : QJsonObject{{QStringLiteral("triangles"), static_cast<qint64>(craft.elements->column.size())},
                                        {QStringLiteral("sample"), static_cast<qint64>(craft.elements->painted)},
                                        {QStringLiteral("modelShown"), false},
                                        {QStringLiteral("colour"), colourOf(craft.elements->firstColour)}});
    }
    QJsonArray targets;
    for (const Label& label : labels_) {
        if (label.shown) {
            names.append(label.text);
        }
        if (label.kind == Label::Kind::Target) {
            targets.append(QJsonObject{{QStringLiteral("name"), label.text},
                                       {QStringLiteral("glyph"), label.glyph},
                                       {QStringLiteral("label"), label.shown},
                                       {QStringLiteral("at"), QJsonArray{label.at.x(), label.at.y()}},
                                       {QStringLiteral("inView"), label.contact},
                                       {QStringLiteral("covered"), label.covered}});
        }
        if (label.kind == Label::Kind::Station) {
            stations.append(QJsonObject{{QStringLiteral("name"), label.text},
                                        {QStringLiteral("glyph"), label.glyph},
                                        {QStringLiteral("label"), label.shown},
                                        {QStringLiteral("contact"), label.contact}});
        }
    }
    const std::size_t count = std::max<std::size_t>(1, data_.crafts.size());
    for (std::size_t k = 0; k < rings_.size(); ++k) {
        const Ring& ring = rings_[k];
        rings.append(QJsonObject{
          {QStringLiteral("station"), static_cast<qint64>(k / count)},
          {QStringLiteral("craft"), static_cast<qint64>(k % count)},
          {QStringLiteral("visible"), ring.visible},
          {QStringLiteral("lambda"), ring.angle},
          {QStringLiteral("opacity"), ring.contact ? style_.ringContactOpacity : style_.ringOpacity},
          {QStringLiteral("colour"), colourName(linear(ring.contact ? style_.link : style_.station))}});
        links.append(links_[k].visible);
    }
    QJsonObject shown;
    for (auto it = toggles_.begin(); it != toggles_.end(); ++it) {
        shown[it.key()] = it.value();
    }
    return {{QStringLiteral("ready"), loaded()},
            {QStringLiteral("frame"), static_cast<qint64>(frame_)},
            {QStringLiteral("frames"), static_cast<qint64>(data_.times.rows())},
            {QStringLiteral("view"), view_.asked},
            {QStringLiteral("styleMode"), style_.mode},
            {QStringLiteral("toggles"), shown},
            {QStringLiteral("origin"), loaded() ? list(origin()) : QJsonArray()},
            {QStringLiteral("crafts"), crafts},
            {QStringLiteral("stars"), on("stars")},
            {QStringLiteral("atmosphere"), data_.earth ? QJsonValue(rimShown_) : QJsonValue()},
            {QStringLiteral("moon"), moon_ == 0 ? QJsonValue() : QJsonValue(list(data_.moon.vector(frame_) - origin()))},
            {QStringLiteral("links"), links},
            {QStringLiteral("stations"), stations},
            {QStringLiteral("targets"), targets},
            {QStringLiteral("rings"), rings},
            {QStringLiteral("labels"), names},
            {QStringLiteral("orrery"),
             data_.planets.empty() ? QJsonValue()
                                   : QJsonObject{{QStringLiteral("visible"), orrery},
                                                 {QStringLiteral("cameraDistance"), length(camera_.position)}}},
            {QStringLiteral("fov"), camera_.fieldOfView},
            {QStringLiteral("cameraDistance"), length(camera_.position)},
            {QStringLiteral("camera"), list(camera_.position)},
            {QStringLiteral("cameraLooks"), list(unit(camera_.target - camera_.position, Vec3{1.0, 0.0, 0.0}))},
            {QStringLiteral("bodyX"), data_.bodyAxes.empty()
                                        ? QJsonValue()
                                        : QJsonValue(list(data_.bodyAxes.bodyTurn(frame_) * Vec3{1.0, 0.0, 0.0}))},
            {QStringLiteral("rotation"), loaded() ? QJsonValue(rotation()) : QJsonValue()},
            {QStringLiteral("times"), loaded() ? QJsonArray{data_.times.values.front(), data_.times.values.back()}
                                               : QJsonArray()},
            {QStringLiteral("pathPoints"), pathPoints},
            {QStringLiteral("trackPoints"), trackPoints},
            {QStringLiteral("temperatures"),
             !temperatures_ ? QJsonValue()
                            : QJsonObject{{QStringLiteral("craft"), static_cast<qint64>(temperatures_->craft)},
                                          {QStringLiteral("case"), temperatures_->name},
                                          {QStringLiteral("frames"), static_cast<qint64>(temperatures_->colours.size())}}},
            {QStringLiteral("thermalMesh"), elements}};
}

} // namespace sms
