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

#include "craft_values.h"

#include <limits>
#include <numbers>

namespace sms {

namespace {

constexpr double kTurn = 2.0 * std::numbers::pi;                   // [rad]
constexpr double kNone = std::numeric_limits<double>::quiet_NaN(); // [-] no such number
constexpr double kSingular = 1e-11;     // [-] or [rad]: below it an orbit is circular or equatorial (service.py)
constexpr double kNoDirection = 1e-12;  // [-] below it a vector of length 1 or so gives no direction (rv2elem)
constexpr double kParabolic = 1e-14;    // [-] of twice the energy over mu / r: no semi-major axis
constexpr double kGimbalLock = 1e-6;    // [-] cosine of the pitch below which yaw and roll turn about one axis
constexpr double kDegrees = 180.0 / std::numbers::pi;
constexpr double kSunDistance = 149597870.7; // [km] of the direction to the Sun, seen from the central body
constexpr double kEulerRank = 3.0;           // [-] of yaw, pitch and roll, where no pointing error says it shorter
constexpr double kNear = 10.0;               // [km] a distance below it is in metres
constexpr double kEccentric = 0.02;          // [-] above it, periapsis and apoapsis say more than the inclination
constexpr double kStationary = 42164.17;     // [km] the semi-major axis of a geostationary orbit

/// `angle` [rad] in [0, one turn).
double
wrapped(double angle)
{
    // Not std::fmod: it needs glibc 2.38, and the package promises 2.34 (packaging/build_core.sh).
    const double turned = angle - kTurn * std::floor(angle / kTurn);
    return turned >= kTurn ? 0.0 : turned;
}

/// The angle from `from` to `to` about `axis`, all of length 1.
double
angleAbout(const Vec3& axis, const Vec3& from, const Vec3& to)
{
    return std::atan2(dot(axis, cross(from, to)), dot(from, to));
}

/// `value` with `decimals` decimals; a dash for one that has no meaning, never "-0.000".
QString
number(double value, int decimals)
{
    if (!std::isfinite(value)) {
        return QStringLiteral("\u2014");
    }
    const double step = std::pow(10.0, -decimals);
    return QString::number(std::abs(value) < 0.5 * step ? 0.0 : value, 'f', decimals);
}

/// `angle` [rad] in degrees; one of a full circle never reads "360.000".
QString
degrees(double angle, bool circle)
{
    constexpr int kDecimals = 3;
    const double value = angle * kDegrees;
    return number(circle && value > 360.0 - 0.0005 ? 0.0 : value, kDecimals);
}

QString
referenceName(Reference reference)
{
    switch (reference) {
        case Reference::Rtn:
            return QStringLiteral("RTN");
        case Reference::Lvlh:
            return QStringLiteral("LVLH");
        case Reference::Inertial:
        case Reference::Scenario:
            break;
    }
    return QStringLiteral("EME2000");
}

/// The angle [rad] between two vectors.
double
between(const Vec3& a, const Vec3& b)
{
    return std::atan2(length(cross(a, b)), dot(a, b));
}

/// The angle [rad] of the turn from the attitude that `craft` is held to, to the one it has; NaN: not known.
double
pointingError(const MissionData& data, const CraftData& craft, std::size_t frame)
{
    const Turn body = craft.attitudes.bodyTurn(frame).back(); // [BN]
    const Vec3 r = craft.positions.vector(frame), v = craft.velocities.vector(frame);
    std::optional<Turn> asked; // [RN]
    switch (craft.hints.aim) {
        case Aim::Unknown:
            return kNone;
        case Aim::Sun:
            return data.sun.empty() ? kNone
                                    : between(craft.hints.axis, body * (data.sun.vector(frame) * kSunDistance - r));
        case Aim::Centre:
            return between(craft.hints.axis, body * -r);
        case Aim::Station: {
            const std::optional<Turn> fixed = data.fixedAxes(frame);
            const auto station = std::find_if(data.stations.begin(), data.stations.end(), [&craft](const StationData& one) {
                return one.name == craft.hints.aimName;
            });
            return !fixed || station == data.stations.end()
                     ? kNone
                     : between(craft.hints.axis, body * (fixed->back() * station->at - r));
        }
        case Aim::Inertial:
            asked = craft.hints.asked;
            break;
        case Aim::Orbit:
            asked = referenceAxes(Reference::Rtn, r, v);
            break;
        case Aim::Velocity: {
            const Vec3 along = unit(v), normal = unit(cross(r, v));
            if (length(normal) > 0.0) {
                asked = Turn::columns(cross(along, normal), along, normal).back();
            }
            break;
        }
    }
    if (!asked) {
        return kNone;
    }
    const std::array<double, 4> q = quaternion(body * asked->back());
    return 2.0 * std::atan2(length(Vec3{q[0], q[1], q[2]}), q[3]);
}

/// `row` of the results at `frame`.
ValueRow
resultAt(const ResultRow& row, std::size_t frame)
{
    const double value = row.values.empty() ? kNone : row.values.number(frame);
    ValueRow out{row.name, number(value, row.digits), row.unit, number(value, row.brief), row.rank};
    if (!row.words.empty()) {
        const auto which = std::isfinite(value) ? static_cast<qsizetype>(std::llround(value)) : qsizetype{-1};
        out.value = which >= 0 && which < row.words.size() ? row.words[which] : QStringLiteral("\u2014");
        out.brief = out.value;
        out.words = true;
    }
    return out;
}

void
addResults(ValueSheet& sheet, const CraftData& craft, const QString& section, std::size_t frame)
{
    for (const ResultRow& row : craft.results) {
        if (row.section == section) {
            sheet.rows.push_back(resultAt(row, frame));
        }
    }
}

/// How far the spacecraft that `craft` flies with is, and how fast that grows.
void
addPartner(ValueSheet& sheet, const MissionData& data, const CraftData& craft, std::size_t frame)
{
    const int which = craft.hints.partner;
    if (which < 0 || static_cast<std::size_t>(which) >= data.crafts.size()) {
        return;
    }
    const CraftData& other = data.crafts[static_cast<std::size_t>(which)];
    const Vec3 way = other.positions.vector(frame) - craft.positions.vector(frame);
    const double far = length(way);
    const double grows = dot(unit(way), other.velocities.vector(frame) - craft.velocities.vector(frame)) * 1000.0;
    const bool near = far < kNear;
    sheet.rows.push_back({QStringLiteral("Distance to ") + other.name, number(near ? far * 1000.0 : far, 3),
                          near ? QStringLiteral("m") : QStringLiteral("km"), number(near ? far * 1000.0 : far, 1), 1.0});
    sheet.rows.push_back({QStringLiteral("Range rate"), number(grows, 4), QStringLiteral("m/s"), number(grows, 2), 4.0});
}

/// The longitude [rad] of the place under `r`, east positive, from -180 to 180 degrees; none: no such ground.
std::optional<double>
longitude(const MissionData& data, const Vec3& r, std::size_t frame)
{
    const std::optional<Turn> fixed = data.fixedAxes(frame);
    if (!fixed) {
        return std::nullopt;
    }
    const Vec3 at = *fixed * r;
    return std::atan2(at.y, at.x);
}

} // namespace

Elements
osculating(const Vec3& r, const Vec3& v, double mu)
{
    const double radius = length(r);
    if (!(mu > 0.0) || !(radius > 0.0) || !std::isfinite(radius) || !std::isfinite(length(v))) {
        return {kNone, kNone, kNone, kNone, kNone, kNone};
    }
    // Without units: the position over its length, the velocity over that of a circular orbit there.
    const Vec3 out = r * (1.0 / radius);
    const Vec3 speed = v * std::sqrt(radius / mu);
    const double energy = 2.0 - dot(speed, speed);
    Elements orbit;
    orbit.semiMajorAxis = std::abs(energy) > kParabolic ? radius / energy : kNone;
    const Vec3 momentum = cross(out, speed);
    if (length(momentum) <= kNoDirection) { // straight up or down: no orbit plane
        return {orbit.semiMajorAxis, 1.0, kNone, kNone, kNone, kNone};
    }
    const Vec3 normal = unit(momentum);
    const Vec3 toPeriapsis = cross(speed, momentum) - out;
    orbit.eccentricity = length(toPeriapsis);
    const Vec3 toNode{-normal.y, normal.x, 0.0};
    const bool noNode = length(toNode) <= kNoDirection;
    const Vec3 node = noNode ? Vec3{1.0, 0.0, 0.0} : unit(toNode);
    const Vec3 periapsis = orbit.eccentricity <= kNoDirection ? node : unit(toPeriapsis);
    orbit.inclination = noNode ? (normal.z >= 0.0 ? 0.0 : std::numbers::pi) : std::atan2(length(toNode), normal.z);
    orbit.raan = wrapped(std::atan2(node.y, node.x));
    orbit.argPeriapsis = wrapped(angleAbout(normal, node, periapsis));
    orbit.trueAnomaly = wrapped(angleAbout(normal, periapsis, out));
    if (orbit.inclination < kSingular) {
        orbit.argPeriapsis = wrapped(orbit.argPeriapsis + orbit.raan);
        orbit.raan = 0.0;
    }
    if (orbit.eccentricity < kSingular) {
        orbit.trueAnomaly = wrapped(orbit.trueAnomaly + orbit.argPeriapsis);
        orbit.argPeriapsis = 0.0;
    }
    if (orbit.eccentricity > 1.0 && orbit.trueAnomaly > std::numbers::pi) { // a hyperbola: before or after periapsis
        orbit.trueAnomaly -= kTurn;
    }
    return orbit;
}

std::array<double, 4>
quaternion(const Turn& dcm)
{
    const auto& m = dcm.m;
    const double trace = m[0] + m[4] + m[8];
    // Four times the square of each part: the largest gives the others without losing digits.
    const std::array<double, 4> squares{1.0 + trace, 1.0 + 2.0 * m[0] - trace, 1.0 + 2.0 * m[4] - trace,
                                        1.0 + 2.0 * m[8] - trace};
    const auto largest = std::max_element(squares.begin(), squares.end()) - squares.begin();
    const double twice = std::sqrt(std::max(squares[static_cast<std::size_t>(largest)], 0.0));
    const double x = m[5] - m[7], y = m[6] - m[2], z = m[1] - m[3];
    const double xy = m[1] + m[3], xz = m[2] + m[6], yz = m[5] + m[7];
    std::array<double, 4> q{}; // q1, q2, q3 and the scalar part q4
    switch (largest) {
        case 0:
            q = {x, y, z, twice * twice};
            break;
        case 1:
            q = {twice * twice, xy, xz, x};
            break;
        case 2:
            q = {xy, twice * twice, yz, y};
            break;
        default:
            q = {xz, yz, twice * twice, z};
            break;
    }
    double size = 0.0;
    for (const double part : q) {
        size += part * part;
    }
    const double scale = (q[3] < 0.0 ? -1.0 : 1.0) / std::sqrt(size);
    for (double& part : q) {
        part *= scale;
    }
    return q;
}

EulerAngles
yawPitchRoll(const Turn& dcm)
{
    const auto& m = dcm.m;
    const double level = std::sqrt(m[0] * m[0] + m[1] * m[1]); // the cosine of the pitch
    const double pitch = std::atan2(-m[2], level);
    if (level < kGimbalLock) {
        return {std::atan2(-m[3], m[4]), pitch, 0.0};
    }
    return {std::atan2(m[1], m[0]), pitch, std::atan2(m[5], m[8])};
}

Reference
referenceNamed(const QString& name)
{
    if (name == u"rtn") {
        return Reference::Rtn;
    }
    if (name == u"scenario") {
        return Reference::Scenario;
    }
    return name == u"lvlh" ? Reference::Lvlh : Reference::Inertial;
}

Reference
fitting(Reference reference, const CraftData& craft)
{
    if (reference != Reference::Scenario) {
        return reference;
    }
    return craft.hints.alongOrbit ? Reference::Rtn : Reference::Inertial;
}

std::optional<Turn>
referenceAxes(Reference reference, const Vec3& r, const Vec3& v)
{
    if (reference == Reference::Inertial || reference == Reference::Scenario) {
        return Turn{};
    }
    const Vec3 radial = unit(r);
    const Vec3 normal = unit(cross(radial, unit(v)));
    if (length(normal) == 0.0) {
        return std::nullopt;
    }
    const Vec3 along = cross(normal, radial);
    return (reference == Reference::Rtn ? Turn::columns(radial, along, normal)
                                        : Turn::columns(along, -normal, -radial))
      .back();
}

bool
ValueSheet::more() const
{
    return !remark && std::any_of(rows.begin(), rows.end(), [](const ValueRow& row) {
        return row.brief.isEmpty() || row.brief != row.value;
    });
}

ValueSheet
orbitSheet(const MissionData& data, std::size_t craft, std::size_t frame)
{
    const CraftData& shown = data.crafts[craft];
    const Vec3 r = shown.positions.vector(frame), v = shown.velocities.vector(frame);
    const Turn axes = shown.elementAxes;
    const Elements orbit = osculating(axes * r, axes * v, data.mu);
    const QString km = QStringLiteral("km"), deg = QStringLiteral("deg");
    QString body = data.bodyName;
    body.remove(QStringLiteral(" Barycenter"));
    const bool above = !shown.altitudes.empty();
    const double high = above ? shown.altitudes.number(frame) : length(r), speed = length(v);
    ValueSheet sheet{QStringLiteral("Osculating orbit"),
                     body + QStringLiteral(", ") +
                       (shown.elementFrame.isEmpty() ? referenceName(Reference::Inertial) : shown.elementFrame),
                     {}};
    sheet.key = QStringLiteral("orbitDetails");
    sheet.heading = QStringLiteral("Orbit");
    sheet.help = QStringLiteral("Altitude above the ellipsoid of the Earth, or above the equatorial radius of another "
                                "body. Speed in the inertial frame.\nClick for the osculating elements and all digits, "
                                "and click again for less.");
    // What the orbit is at the start decides on the first values, so that they stay the same during the run.
    const Elements start = osculating(axes * shown.positions.vector(0), axes * shown.velocities.vector(0), data.mu);
    const bool stationary = data.earth && std::abs(start.semiMajorAxis / kStationary - 1.0) < 0.01 && start.eccentricity < kEccentric;
    const bool atPoint = std::any_of(shown.results.begin(), shown.results.end(),
                                     [](const ResultRow& row) { return row.section == u"orbit"; }); // a libration point
    const bool apsides = !atPoint && (shown.hints.burns || start.eccentricity > kEccentric);
    const double inclinationRank = stationary ? 6.0 : (apsides || atPoint || shown.hints.partner >= 0 ? -1.0 : 14.0);
    sheet.rows = {{above ? QStringLiteral("Altitude") : QStringLiteral("Distance from centre"), number(high, 3), km,
                   number(high, 1), 0.0},
                  {QStringLiteral("Speed"), number(speed, 6), QStringLiteral("km/s"), number(speed, 3),
                   stationary ? -1.0 : (apsides ? 5.0 : 12.0)}};
    addPartner(sheet, data, shown, frame);
    addResults(sheet, shown, QStringLiteral("orbit"), frame);
    if (const auto east = stationary ? longitude(data, r, frame) : std::nullopt) {
        sheet.rows.push_back({QStringLiteral("Longitude"), degrees(*east, false), deg, number(*east * kDegrees, 2), 1.0});
    }
    if (!shown.sunlight.empty()) {
        const double light = 100.0 * shown.sunlight.number(frame);
        sheet.rows.push_back({QStringLiteral("Sunlight"), number(light, 1), QStringLiteral("%"), number(light, 0),
                              shown.hints.needsSun ? 9.0 : -1.0});
    }
    sheet.rows.push_back({QStringLiteral("Semi-major axis"), number(orbit.semiMajorAxis, 3), km, {}, -1.0,
                          QStringLiteral("Osculating elements"), sheet.frame});
    sheet.rows.push_back({QStringLiteral("Eccentricity"), number(orbit.eccentricity, 6), {}});
    if (data.bodyRadius > 0.0) {
        const auto apsis = [&](const QString& name, double factor, double rank) {
            const double height = orbit.semiMajorAxis * factor - data.bodyRadius;
            sheet.rows.push_back({name, number(height, 3), km, number(height, 1), apsides ? rank : -1.0});
        };
        apsis(QStringLiteral("Periapsis altitude"), 1.0 - orbit.eccentricity, 7.0);
        if (orbit.eccentricity < 1.0) {
            apsis(QStringLiteral("Apoapsis altitude"), 1.0 + orbit.eccentricity, 7.1);
        }
    }
    sheet.rows.push_back({QStringLiteral("Inclination"), degrees(orbit.inclination, false), deg,
                          number(orbit.inclination * kDegrees, 2), inclinationRank});
    sheet.rows.push_back({QStringLiteral("RAAN"), degrees(orbit.raan, true), deg});
    sheet.rows.push_back({QStringLiteral("Arg. of periapsis"), degrees(orbit.argPeriapsis, true), deg});
    sheet.rows.push_back({QStringLiteral("True anomaly"), degrees(orbit.trueAnomaly, true), deg});
    return sheet;
}

ValueSheet
attitudeSheet(const MissionData& data, std::size_t craft, std::size_t frame, Reference wanted)
{
    const CraftData& shown = data.crafts[craft];
    const Reference reference = fitting(wanted, shown);
    ValueSheet sheet{QStringLiteral("Attitude"), QStringLiteral("body from ") + referenceName(reference), {}};
    sheet.key = QStringLiteral("attitudeDetails");
    sheet.heading = sheet.title;
    if (shown.attitudes.empty() || shown.nominal) { // never the attitude the view made up to draw it
        sheet.rows.push_back({QStringLiteral("No attitude in this run"), {}, {}});
        sheet.remark = true;
        return sheet;
    }
    sheet.help = QStringLiteral("Pointing error: the angle between the attitude and the one it is held to.\nEuler angles "
                                "in the sequence 3-2-1: yaw about z, then pitch about y, then roll about x.\nThe "
                                "quaternion is as Markley and Crassidis write it, with the scalar part q4 last.\nClick "
                                "for all of them and all digits, and click again for less.");
    const QString deg = QStringLiteral("deg"), from = QStringLiteral("from ") + referenceName(reference);
    addResults(sheet, shown, QStringLiteral("attitude"), frame);
    const bool detumbles = std::any_of(sheet.rows.begin(), sheet.rows.end(), [](const ValueRow& row) { return row.words; });
    const bool recorded = std::any_of(sheet.rows.begin(), sheet.rows.end(), [](const ValueRow& row) { return !row.words; });
    if (const double error = recorded ? kNone : pointingError(data, shown, frame); std::isfinite(error)) {
        sheet.rows.push_back({QStringLiteral("Pointing error"), number(error * kDegrees, 4), deg, number(error * kDegrees, 3), 2.0});
    }
    const bool measured = std::any_of(sheet.rows.begin(), sheet.rows.end(), [](const ValueRow& row) { return !row.words; });
    sheet.note = measured ? shown.hints.aimName : from;
    const auto axes = referenceAxes(reference, shown.positions.vector(frame), shown.velocities.vector(frame));
    std::array<double, 4> q{kNone, kNone, kNone, kNone};
    EulerAngles angles{kNone, kNone, kNone};
    if (axes) {
        const Turn dcm = shown.attitudes.bodyTurn(frame).back() * axes->back(); // [BN][RN]^T
        q = quaternion(dcm);
        angles = yawPitchRoll(dcm);
    }
    const auto angle = [&](const QString& name, double value) {
        sheet.rows.push_back({name, degrees(value, false), deg, number(value * kDegrees, 1), measured ? -1.0 : kEulerRank});
    };
    const std::size_t first = sheet.rows.size();
    angle(QStringLiteral("Yaw"), angles.yaw);
    angle(QStringLiteral("Pitch"), angles.pitch);
    angle(QStringLiteral("Roll"), angles.roll);
    if (first > 0) { // something is above them
        sheet.rows[first].group = QStringLiteral("Euler angles, 3-2-1");
        sheet.rows[first].note = from;
    }
    const auto part = [&](const QString& name, double value) { sheet.rows.push_back({name, number(value, 6), {}}); };
    part(QStringLiteral("q1"), q[0]);
    sheet.rows.back().group = QStringLiteral("Quaternion");
    part(QStringLiteral("q2"), q[1]);
    part(QStringLiteral("q3"), q[2]);
    part(QStringLiteral("q4 (scalar)"), q[3]);
    const QString rates = QStringLiteral("Body rate");
    if (!shown.rates.empty()) { // always these, whatever the attitude is measured from: the note says so
        const Vec3 rate = shown.rates.vector(frame) * kDegrees;
        const QString degPerSecond = QStringLiteral("deg/s");
        const auto axis = [&](const QString& name, double value) {
            sheet.rows.push_back({QStringLiteral("Rate ") + name, number(value, 6), degPerSecond, {}, -1.0, {}, {}, name});
        };
        axis(QStringLiteral("x"), rate.x);
        sheet.rows.back().group = rates;
        sheet.rows.back().note = QStringLiteral("from ") + referenceName(Reference::Inertial);
        axis(QStringLiteral("y"), rate.y);
        axis(QStringLiteral("z"), rate.z);
        sheet.rows.push_back({rates, number(length(rate), 6), degPerSecond, number(length(rate), 3),
                              shown.hints.controlled && !detumbles ? 6.5 : 2.9, {}, {}, QStringLiteral("Total")});
    } else if (data.live) {
        sheet.rows.push_back({QStringLiteral("Body rate: once the run has finished"), {}, {}, {}, -1.0, rates, {},
                              QStringLiteral("Once the run has finished")});
    }
    return sheet;
}

ValueSheet
systemsSheet(const MissionData& data, std::size_t craft, std::size_t frame)
{
    const CraftData& shown = data.crafts[craft];
    ValueSheet sheet{QStringLiteral("Systems"), {}, {}};
    sheet.key = QStringLiteral("systemsDetails");
    sheet.heading = sheet.title;
    sheet.help = QStringLiteral("Ground contact: the stations that have the spacecraft above their lowest elevation.\nThe "
                                "other values are those that the run recorded.\nClick for all of them and all digits, "
                                "and click again for less.");
    if (!data.stations.empty()) {
        QStringList names;
        for (const StationData& station : data.stations) {
            if (craft < station.visible.size() && !station.visible[craft].empty() && station.visible[craft].number(frame) > 0.5) {
                names.push_back(station.name);
            }
        }
        ValueRow contact{QStringLiteral("Ground contact"), names.join(QStringLiteral(", ")), {}, {}, 4.0};
        if (names.empty()) {
            contact.value = QStringLiteral("none");
        }
        contact.brief = names.size() > 1 ? QStringLiteral("%1 stations").arg(names.size()) : contact.value;
        contact.words = true;
        sheet.rows.push_back(std::move(contact));
    }
    addResults(sheet, shown, QStringLiteral("systems"), frame);
    if (data.live && shown.hints.moreLater && !sheet.rows.empty()) {
        sheet.rows.push_back({QStringLiteral("The rest once the run has finished"), {}, {}});
    }
    return sheet;
}

void
firstValues(std::vector<ValueSheet>& sheets, std::size_t most)
{
    std::vector<ValueRow*> wanted;
    for (ValueSheet& sheet : sheets) {
        for (ValueRow& row : sheet.rows) {
            if (row.rank < 0.0) {
                row.brief.clear();
            } else {
                wanted.push_back(&row);
            }
        }
    }
    std::stable_sort(wanted.begin(), wanted.end(), [](const ValueRow* a, const ValueRow* b) { return a->rank < b->rank; });
    if (wanted.size() <= most) {
        return;
    }
    const bool split = wanted[most - 1]->rank == kEulerRank && wanted[most]->rank == kEulerRank;
    for (std::size_t k = 0; k < wanted.size(); ++k) {
        if (k >= most || (split && wanted[k]->rank == kEulerRank)) {
            wanted[k]->brief.clear();
        }
    }
}

} // namespace sms
