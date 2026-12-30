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
            break;
    }
    return QStringLiteral("EME2000");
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
    return name == u"lvlh" ? Reference::Lvlh : Reference::Inertial;
}

std::optional<Turn>
referenceAxes(Reference reference, const Vec3& r, const Vec3& v)
{
    if (reference == Reference::Inertial) {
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
    return std::any_of(rows.begin(), rows.end(), [](const ValueRow& row) { return !row.value.isEmpty() && row.brief.isEmpty(); });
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
    sheet.rows = {{above ? QStringLiteral("Altitude") : QStringLiteral("Distance from centre"), number(high, 3), km,
                   number(high, 1)},
                  {QStringLiteral("Speed"), number(speed, 6), QStringLiteral("km/s"), number(speed, 3)},
                  {QStringLiteral("Semi-major axis"), number(orbit.semiMajorAxis, 3), km, {},
                   QStringLiteral("Osculating elements"), sheet.frame},
                  {QStringLiteral("Eccentricity"), number(orbit.eccentricity, 6), {}},
                  {QStringLiteral("Inclination"), degrees(orbit.inclination, false), deg},
                  {QStringLiteral("RAAN"), degrees(orbit.raan, true), deg},
                  {QStringLiteral("Arg. of periapsis"), degrees(orbit.argPeriapsis, true), deg},
                  {QStringLiteral("True anomaly"), degrees(orbit.trueAnomaly, true), deg}};
    return sheet;
}

ValueSheet
attitudeSheet(const MissionData& data, std::size_t craft, std::size_t frame, Reference reference)
{
    const CraftData& shown = data.crafts[craft];
    ValueSheet sheet{QStringLiteral("Attitude"), QStringLiteral("body from ") + referenceName(reference), {}};
    sheet.key = QStringLiteral("attitudeDetails");
    sheet.heading = sheet.title;
    if (shown.attitudes.empty() || shown.nominal) { // never the attitude the view made up to draw it
        sheet.rows.push_back({QStringLiteral("No attitude in this run"), {}, {}});
        return sheet;
    }
    sheet.note = QStringLiteral("from ") + referenceName(reference);
    sheet.help = QStringLiteral("Euler angles in the sequence 3-2-1: yaw about z, then pitch about y, then roll about x."
                                "\nThe quaternion is as Markley and Crassidis write it, with the scalar part q4 last."
                                "\nClick for the quaternion, the body rate and all digits, and click again for less.");
    const auto axes = referenceAxes(reference, shown.positions.vector(frame), shown.velocities.vector(frame));
    std::array<double, 4> q{kNone, kNone, kNone, kNone};
    EulerAngles angles{kNone, kNone, kNone};
    if (axes) {
        const Turn dcm = shown.attitudes.bodyTurn(frame).back() * axes->back(); // [BN][RN]^T
        q = quaternion(dcm);
        angles = yawPitchRoll(dcm);
    }
    const auto angle = [](const QString& name, double value) {
        return ValueRow{name, degrees(value, false), QStringLiteral("deg"), number(value * kDegrees, 1)};
    };
    sheet.rows = {angle(QStringLiteral("Yaw"), angles.yaw), angle(QStringLiteral("Pitch"), angles.pitch),
                  angle(QStringLiteral("Roll"), angles.roll),
                  {QStringLiteral("q1"), number(q[0], 6), {}, {}, QStringLiteral("Quaternion")},
                  {QStringLiteral("q2"), number(q[1], 6), {}},
                  {QStringLiteral("q3"), number(q[2], 6), {}},
                  {QStringLiteral("q4 (scalar)"), number(q[3], 6), {}}};
    const QString rates = QStringLiteral("Body rate");
    if (!shown.rates.empty()) { // always these, whatever the attitude is measured from: the note says so
        const Vec3 rate = shown.rates.vector(frame) * kDegrees;
        const QString degPerSecond = QStringLiteral("deg/s");
        const QString inertial = QStringLiteral("from ") + referenceName(Reference::Inertial);
        sheet.rows.push_back({QStringLiteral("Rate x"), number(rate.x, 6), degPerSecond, {}, rates, inertial,
                              QStringLiteral("x")});
        sheet.rows.push_back({QStringLiteral("Rate y"), number(rate.y, 6), degPerSecond, {}, {}, {}, QStringLiteral("y")});
        sheet.rows.push_back({QStringLiteral("Rate z"), number(rate.z, 6), degPerSecond, {}, {}, {}, QStringLiteral("z")});
    } else if (data.live) {
        sheet.rows.push_back({QStringLiteral("Body rate: once the run has finished"), {}, {}, {}, rates, {},
                              QStringLiteral("Once the run has finished")});
    }
    return sheet;
}

} // namespace sms
