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

#include "mission_data.h"

#include "footprint.h"

#include <QHash>
#include <QJsonArray>

#include <limits>

namespace sms {

namespace {

void
gather(const QJsonValue& value, std::vector<double>& into)
{
    if (value.isArray()) {
        for (const QJsonValue inner : value.toArray()) {
            gather(inner, into);
        }
    } else {
        into.push_back(value.isBool() ? (value.toBool() ? 1.0 : 0.0) : value.toDouble());
    }
}

void
add(Table& to, const QJsonValue& value)
{
    const std::vector<double> more = readNumbers(value);
    to.values.insert(to.values.end(), more.begin(), more.end());
}

/// Only where the run has this from its start.
void
addTo(Table& to, const QJsonValue& value)
{
    if (!to.empty()) {
        add(to, value);
    }
}

ArrayDrive
readDrive(const QJsonObject& spec)
{
    ArrayDrive drive;
    const std::vector<double> runs = readNumbers(spec[u"runs"]);
    for (std::size_t k = 0; k + 1 < runs.size(); k += 2) {
        drive.runs.emplace_back(static_cast<int>(runs[k]), static_cast<int>(runs[k + 1]));
    }
    drive.hinge = readVector(spec[u"o"]);
    drive.axis = unit(readVector(spec[u"a"]), {1.0, 0.0, 0.0});
    drive.tips = !spec[u"h"].isNull() && !spec[u"h"].isUndefined();
    drive.tipAxis = drive.tips ? unit(readVector(spec[u"h"]), {0.0, 1.0, 0.0}) : Vec3{0.0, 1.0, 0.0};
    drive.startAngle = spec[u"a0"].toDouble();
    drive.startTip = spec[u"t0"].toDouble();
    add(drive.angles, spec[u"angle"]);
    add(drive.tipAngles, spec[u"tip"]);
    add(drive.poses, spec[u"pose"]);
    return drive;
}

/// Numbers of which some can be missing: those are not a number then.
void
addRow(Table& to, const QJsonValue& numbers)
{
    for (const QJsonValue value : numbers.toArray()) {
        to.values.push_back(value.toDouble(std::numeric_limits<double>::quiet_NaN()));
    }
}

ResultRow
readResultRow(const QJsonValue& spec)
{
    ResultRow row{spec[u"section"].toString(), spec[u"name"].toString(), spec[u"unit"].toString(), {},
                  spec[u"digits"].toInt(), spec[u"brief"].toInt(), spec[u"rank"].toDouble(-1.0), {}};
    addRow(row.values, spec[u"v"]);
    for (const QJsonValue word : spec[u"words"].toArray()) {
        row.words.push_back(word.toString());
    }
    return row;
}

ValueHints
readHints(const QJsonValue& spec)
{
    static const QHash<QString, Aim> kAims{{QStringLiteral("orbit"), Aim::Orbit},
                                           {QStringLiteral("velocity"), Aim::Velocity},
                                           {QStringLiteral("inertial"), Aim::Inertial},
                                           {QStringLiteral("sun"), Aim::Sun},
                                           {QStringLiteral("centre"), Aim::Centre},
                                           {QStringLiteral("station"), Aim::Station}};
    ValueHints hints;
    hints.partner = spec[u"partner"].toInt(-1);
    hints.aim = kAims.value(spec[u"aim"].toString(), Aim::Unknown);
    hints.aimName = spec[u"aim_name"].toString();
    hints.axis = unit(readVector(spec[u"axis"]), {0.0, 0.0, 1.0});
    const std::vector<double> asked = readNumbers(spec[u"asked"]);
    if (asked.size() == hints.asked.m.size()) {
        std::copy(asked.begin(), asked.end(), hints.asked.m.begin());
    }
    hints.alongOrbit = spec[u"along_orbit"].toBool();
    hints.controlled = spec[u"controlled"].toBool();
    hints.burns = spec[u"burns"].toBool();
    hints.moreLater = spec[u"more_later"].toBool();
    hints.needsSun = spec[u"needs_sun"].toBool();
    return hints;
}

CraftData
readCraft(const QJsonObject& spec)
{
    CraftData craft;
    craft.name = spec[u"name"].toString();
    craft.size = spec[u"size"].toDouble(1.0);
    add(craft.positions, spec[u"pos"]);
    add(craft.velocities, spec[u"vel"]);
    add(craft.altitudes, spec[u"alt"]);
    add(craft.attitudes, spec[u"dcm"]);
    add(craft.rates, spec[u"rate"]);
    add(craft.path, spec[u"path"]);
    add(craft.believed, spec[u"bdcm"]);
    add(craft.estimatedSun, spec[u"esun"]);
    add(craft.sunlight, spec[u"sunlight"]);
    add(craft.track, spec[u"track"]);
    add(craft.trackTimes, spec[u"tt"]);
    const std::vector<double> axes = readNumbers(spec[u"element_dcm"]);
    if (axes.size() == craft.elementAxes.m.size()) {
        std::copy(axes.begin(), axes.end(), craft.elementAxes.m.begin());
    }
    craft.nominal = spec[u"nominal"].toBool();
    craft.elementFrame = spec[u"element_frame"].toString();
    const QJsonObject mesh = spec[u"mesh"].toObject();
    add(craft.points, mesh[u"p"]);
    add(craft.normals, mesh[u"n"]);
    add(craft.colours, mesh[u"c"]);
    for (const QJsonValue item : spec[u"equipment"].toArray()) {
        const QString kind = item[u"kind"].toString();
        craft.equipment.push_back({item[u"name"].toString(), readVector(item[u"p"]),
                                   readVector(item[u"b"]), item[u"fov"].toDouble(-1.0),
                                   item[u"plume"].toDouble(-1.0),
                                   kind == u"coarse_sun_sensor" || kind == u"fine_sun_sensor"});
    }
    for (const QJsonValue given : spec[u"looks"].toArray()) {
        GroundLook look{given[u"name"].toString(), {}, unit(readVector(given[u"axis"]), {1.0, 0.0, 0.0}),
                        given[u"horizon"].toDouble(-1.0)};
        for (const QJsonValue direction : given[u"loop"].toArray()) {
            look.loop.push_back(unit(readVector(direction), look.axis));
        }
        craft.looks.push_back(std::move(look));
    }
    for (const QJsonValue drive : spec[u"turns"].toArray()) {
        craft.drives.push_back(readDrive(drive.toObject()));
    }
    const QJsonValue values = spec[u"values"];
    craft.hints = readHints(values);
    for (const QJsonValue row : values[u"rows"].toArray()) {
        craft.results.push_back(readResultRow(row));
    }
    return craft;
}

} // namespace

std::vector<double>
readNumbers(const QJsonValue& value)
{
    std::vector<double> out;
    if (!value.isNull() && !value.isUndefined()) {
        gather(value, out);
    }
    return out;
}

Vec3
readVector(const QJsonValue& value)
{
    const std::vector<double> v = readNumbers(value);
    return v.size() >= 3 ? Vec3{v[0], v[1], v[2]} : Vec3{};
}

Turn
Table::bodyTurn(std::size_t k) const
{
    if (empty()) {
        return {};
    }
    Turn turn;
    std::copy_n(row(k), 9, turn.m.begin());
    return turn.back();
}

Place
Table::pose(std::size_t k) const
{
    const double* from = row(k);
    Place place{{from[9], from[10], from[11]}, {}};
    std::copy_n(from, 9, place.turn.m.begin());
    return place;
}

std::optional<Turn>
MissionData::fixedAxes(std::size_t k) const
{
    if (bodyRadius <= 0.0 || !bodyTriangles.empty() || bodyName == u"Sun") {
        return std::nullopt;
    }
    if (!fixedDcm.empty()) {
        return fixedDcm.bodyTurn(k).back();
    }
    if (!bodyAxes.empty()) {
        return bodyAxes.bodyTurn(k).back();
    }
    return rotation.empty() ? std::nullopt : std::optional(Turn::about({0.0, 0.0, 1.0}, -rotation.number(k)));
}

Ellipsoid
MissionData::ellipsoid() const
{
    return {bodyRadius, bodyRadius * (1.0 - flattening)};
}

MissionData
MissionData::read(const QJsonObject& spec)
{
    MissionData data;
    data.epochMs = spec[u"epoch_ms"].toDouble();
    add(data.times, spec[u"times"]);
    const QJsonObject body = spec[u"body"].toObject();
    data.bodyName = body[u"name"].toString();
    data.bodyRadius = body[u"radius"].toDouble();
    data.flattening = body[u"flattening"].toDouble();
    data.mu = body[u"mu"].toDouble();
    data.live = spec[u"live"].toBool();
    data.earth = body[u"earth"].toBool();
    data.bodyPicture = body[u"picture"].toString();
    const QJsonObject shape = body[u"shape"].toObject();
    add(data.bodyPoints, shape[u"p"]);
    add(data.bodyNormals, shape[u"n"]);
    for (const double corner : readNumbers(shape[u"t"])) {
        data.bodyTriangles.push_back(static_cast<std::uint32_t>(corner));
    }
    add(data.bodyAxes, body[u"dcm"]);
    add(data.rotation, body[u"rotation"]);
    add(data.fixedDcm, body[u"fixed"]);
    add(data.sun, spec[u"sun"]);
    add(data.moon, spec[u"moon"]);
    data.moonRadius = spec[u"moon_radius"].toDouble();
    for (const QJsonValue craft : spec[u"crafts"].toArray()) {
        data.crafts.push_back(readCraft(craft.toObject()));
    }
    for (const QJsonValue given : spec[u"stations"].toArray()) {
        StationData station{given[u"name"].toString(), readVector(given[u"p"]), given[u"min_el"].toDouble(), {}};
        for (const QJsonValue craft : given[u"visible"].toArray()) {
            add(station.visible.emplace_back(), craft);
        }
        station.visible.resize(data.crafts.size());
        data.stations.push_back(std::move(station));
    }
    data.extent = spec[u"extent"].toDouble(1.0);
    data.orbitFraction = spec[u"orbit_fraction"].toDouble(data.orbitFraction);
    data.trailFrames = spec[u"trail_frames"].toInt();
    const QJsonObject orrery = spec[u"orrery"].toObject();
    add(data.bodyFromSun, orrery[u"body"]);
    data.orreryExtent = orrery[u"extent"].toDouble();
    for (const QJsonValue given : orrery[u"planets"].toArray()) {
        PlanetData& planet = data.planets.emplace_back();
        planet.name = given[u"name"].toString();
        add(planet.positions, given[u"pos"]);
        add(planet.orbit, given[u"orbit"]);
    }
    return data;
}

void
MissionData::append(const QJsonObject& more)
{
    add(times, more[u"times"]);
    addTo(rotation, more[u"rotation"]);
    addTo(bodyAxes, more[u"body_dcm"]);
    addTo(fixedDcm, more[u"body_fixed"]);
    addTo(sun, more[u"sun"]);
    addTo(moon, more[u"moon"]);
    const QJsonArray newCrafts = more[u"crafts"].toArray(), seen = more[u"visible"].toArray();
    for (std::size_t n = 0; n < crafts.size(); ++n) {
        const QJsonValue spec = newCrafts[static_cast<qsizetype>(n)];
        CraftData& craft = crafts[n];
        add(craft.positions, spec[u"pos"]);
        add(craft.velocities, spec[u"vel"]);
        addTo(craft.altitudes, spec[u"alt"]);
        addTo(craft.attitudes, spec[u"dcm"]);
        addTo(craft.rates, spec[u"rate"]);
        add(craft.path, spec[u"path"]);
        addTo(craft.sunlight, spec[u"sunlight"]);
        const QJsonArray rows = spec[u"rows"].toArray();
        for (std::size_t k = 0; k < craft.results.size(); ++k) {
            addRow(craft.results[k].values, rows[static_cast<qsizetype>(k)]);
        }
        if (!craft.track.empty()) {
            add(craft.track, spec[u"track"]);
            addTo(craft.trackTimes, spec[u"tt"]);
        }
        const QJsonArray turns = spec[u"turns"].toArray();
        for (std::size_t k = 0; k < craft.drives.size(); ++k) {
            addTo(craft.drives[k].angles, turns[static_cast<qsizetype>(k)][u"angle"]);
            addTo(craft.drives[k].tipAngles, turns[static_cast<qsizetype>(k)][u"tip"]);
            addTo(craft.drives[k].poses, turns[static_cast<qsizetype>(k)][u"pose"]);
        }
    }
    for (std::size_t k = 0; k < stations.size(); ++k) {
        for (std::size_t n = 0; n < stations[k].visible.size(); ++n) {
            add(stations[k].visible[n], seen[static_cast<qsizetype>(k)][static_cast<qsizetype>(n)]);
        }
    }
    extent = std::max(extent, more[u"extent"].toDouble());
}

} // namespace sms
