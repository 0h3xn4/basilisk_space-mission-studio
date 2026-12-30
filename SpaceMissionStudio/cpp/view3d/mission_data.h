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
// What the 3D view of a run shows, as the app describes it (spacemissionstudio/gui/mission_view_payload.py):
// kilometres and seconds in the run's inertial frame, one row per frame.

#pragma once

#include "maths.h"

#include <QJsonObject>
#include <QString>
#include <QStringList>

#include <cstdint>
#include <optional>
#include <vector>

namespace sms {

/// Rows of numbers, all of one width; no rows where the run has no such data.
struct Table
{
    std::vector<double> values;
    std::size_t width = 1;

    std::size_t rows() const { return values.size() / width; }
    bool empty() const { return values.empty(); }
    /// Row `k`, or the last one.
    const double* row(std::size_t k) const { return values.data() + width * std::min(k, rows() - 1); }
    double number(std::size_t k) const { return *row(k); }
    Vec3 vector(std::size_t k) const { return {row(k)[0], row(k)[1], row(k)[2]}; }
    /// A direction cosine matrix [BN], given row by row, as the turn from the body's axes to N.
    Turn bodyTurn(std::size_t k) const;
    /// A turn, given row by row, and the shift after it, as the place they make.
    Place pose(std::size_t k) const;
};

struct Equipment
{
    QString name;
    Vec3 at;
    Vec3 boresight;
    double fieldOfView = -1.0; ///< [deg] from edge to edge; negative: none
    double plume = -1.0;       ///< [deg] half of it
    bool sunSensor = false;    ///< its field of view has a switch of its own (decision VAL-8)
};

/// What looks at the ground: a camera (spacemissionstudio/engine/footprint.py).
struct GroundLook
{
    QString name;
    std::vector<Vec3> loop;       ///< the edge of its field of view: unit vectors in the body frame, right-handed
    Vec3 axis;                    ///< a unit vector inside it
    double leastElevation = -1.0; ///< [deg] 0 or more: it sees everything from where it is so high, whatever the loop
};

/// What moves on a spacecraft: a solar array on its drive, with the triangles that turn and the angles of each frame,
/// or a segment of an arm or a boom, with where it is in each frame (decision MB-37).
struct ArrayDrive
{
    std::vector<std::pair<int, int>> runs; ///< of triangles, from and to
    Vec3 hinge;
    Vec3 axis;
    bool tips = false; ///< a drive with a second axis
    Vec3 tipAxis;
    double startAngle = 0.0; ///< [deg]
    double startTip = 0.0;
    Table angles;
    Table tipAngles;
    Table poses{{}, 12}; ///< a segment's turn, row by row, and shift [km]; one row: it does not move; none: a drive
};

/// A row of the card of values that only the results of the run have (spacemissionstudio/engine/scene_values.py).
struct ResultRow
{
    QString section; ///< `orbit`, `attitude` or `systems`
    QString name;
    QString unit;
    Table values;        ///< one per frame; not a number: none there
    int digits = 0;      ///< decimals of the open section
    int brief = 0;       ///< and of the closed one
    double rank = -1.0;  ///< how soon the closed card has it, the lowest first; negative: never
    QStringList words;   ///< the text that each value stands for; none: numbers
};

/// What an attitude is held to all through the run.
enum class Aim
{
    Unknown, ///< or nothing
    Orbit,   ///< the axes of Reference::Rtn (Basilisk's hillPoint)
    Velocity, ///< y along the velocity, z along the orbit normal (velocityPoint)
    Inertial, ///< `asked`
    Sun,      ///< `axis` at the Sun
    Centre,   ///< `axis` at the centre of the central body
    Station,  ///< `axis` at the ground station `aimName`
};

/// What the scenario says about a spacecraft, for the choice of its first values (decision VAL-10).
struct ValueHints
{
    int partner = -1;        ///< the spacecraft it flies with
    Aim aim = Aim::Unknown;
    QString aimName;
    Vec3 axis{0.0, 0.0, 1.0}; ///< of the body, which looks at the Sun or the target
    Turn asked;              ///< [RN]
    bool alongOrbit = false; ///< its attitude is easiest to read from the orbit's axes
    bool controlled = false;
    bool burns = false;    ///< it changes its orbit
    bool moreLater = false; ///< the finished run has more rows than the live one
    bool needsSun = false; ///< it lives from the Sun, or points at it
};

struct CraftData
{
    QString name;
    double size = 1.0;
    Table positions{{}, 3}, velocities{{}, 3}, altitudes, attitudes{{}, 9}, path{{}, 3};
    Table believed{{}, 9}, estimatedSun{{}, 3}, track{{}, 2}, trackTimes;
    Table sunlight; ///< the part of the Sun's light that reaches it: 1 in full light, 0 in the umbra; none: always lit
    Table rates{{}, 3};   ///< [rad/s] of the body relative to EME2000, along its own axes
    bool nominal = false; ///< the run has no attitude: `attitudes` is only how the view draws it
    Turn elementAxes;     ///< from EME2000 to the axes the scenario gives its orbital elements in
    QString elementFrame; ///< their name; empty: EME2000
    Table points{{}, 3}, normals{{}, 3}, colours{{}, 3}; ///< the model's triangles in the body frame
    std::vector<Equipment> equipment;
    std::vector<ArrayDrive> drives;
    std::vector<GroundLook> looks;
    ValueHints hints;
    std::vector<ResultRow> results; ///< none while a run goes on
};

struct StationData
{
    QString name;
    Vec3 at; ///< fixed to the body
    double leastElevation = 0.0;
    std::vector<Table> visible; ///< per spacecraft
};

struct PlanetData
{
    QString name;
    Table positions{{}, 3}, orbit{{}, 3}; ///< from the Sun
};

struct Ellipsoid;

struct MissionData
{
    double epochMs = 0.0;
    Table times;
    QString bodyName;
    double bodyRadius = 0.0;
    double flattening = 0.0;
    double mu = 0.0; ///< [km^3/s^2] as the run has it; 0: not known
    bool live = false; ///< a run that goes on: its samples have no body rate (decision VAL-6)
    bool earth = false;
    QString bodyPicture;            ///< its map: `<name>_4k.jpg` and `<name>_2k.jpg`; empty: a plain colour
    Table bodyPoints{{}, 3}, bodyNormals{{}, 3}; ///< a small body's own shape, in the frame it turns with
    std::vector<std::uint32_t> bodyTriangles;
    Table bodyAxes{{}, 9};          ///< [PN] of another body than the Earth
    Table fixedDcm{{}, 9};          ///< [FN] of the Earth-fixed frame that the run used, for places on the ground
    Table rotation, sun{{}, 3}, moon{{}, 3};
    double moonRadius = 0.0;
    std::vector<CraftData> crafts;
    std::vector<StationData> stations;
    double extent = 1.0;
    double orbitFraction = 0.04;
    int trailFrames = 0;
    Table bodyFromSun{{}, 3};
    double orreryExtent = 0.0;
    std::vector<PlanetData> planets;

    /// The turn from N to the frame that turns with the body, for places on its ellipsoid; none: no such ground.
    std::optional<Turn> fixedAxes(std::size_t k) const;
    Ellipsoid ellipsoid() const;

    static MissionData read(const QJsonObject& spec);
    /// More frames of a live run.
    void append(const QJsonObject& more);
};

/// The numbers of a list, or of a list of lists, one after the other; null: none.
std::vector<double> readNumbers(const QJsonValue& value);
Vec3 readVector(const QJsonValue& value);

} // namespace sms
