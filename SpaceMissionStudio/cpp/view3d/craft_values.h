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
// The numbers of one spacecraft at one frame, for the sheets over the picture: its orbit as osculating elements, and
// its attitude as a quaternion and as 3-2-1 Euler angles, with the body rate. All from the positions, velocities,
// attitudes and rates of the run (decision VAL-1): nothing here reaches back into it. What its equipment does comes as
// rows that the app read from the results (decision VAL-10).

#pragma once

#include "mission_data.h"

#include <optional>

namespace sms {

/// Classical elements of the orbit a spacecraft is on at one moment; NaN where one has no meaning.
struct Elements
{
    double semiMajorAxis = 0.0; ///< [km], negative on a hyperbola
    double eccentricity = 0.0;  ///< [-]
    double inclination = 0.0;   ///< [rad]
    double raan = 0.0;          ///< [rad] right ascension of the ascending node
    double argPeriapsis = 0.0;  ///< [rad]
    double trueAnomaly = 0.0;   ///< [rad]
};

/// The elements of the state `r` [km], `v` [km/s] about a body of `mu` [km^3/s^2].
///
/// The formulas are the usual ones (Schaub and Junkins, Analytical Mechanics of Space Systems, chapter 9); what a
/// circular or an equatorial orbit does to the angles is as in the run's own recorded elements
/// (engine/service.py, _fold_singular_angles), so that both say the same.
Elements osculating(const Vec3& r, const Vec3& v, double mu);

/// The quaternion of a direction cosine matrix from the reference to the body, as Markley and Crassidis write it
/// (decision VAL-7): the vector part first, the scalar part last and not negative, so that
/// A(q) = (q4^2 - |v|^2) I + 2 v v^T - 2 q4 [v x] with v = (q1, q2, q3). By Shepperd's method.
std::array<double, 4> quaternion(const Turn& dcm);

/// 3-2-1 Euler angles [rad] of a direction cosine matrix.
struct EulerAngles
{
    double yaw = 0.0;
    double pitch = 0.0;
    double roll = 0.0; ///< 0 where the pitch is 90 degrees and only yaw and roll together have a meaning
};
EulerAngles yawPitchRoll(const Turn& dcm);

/// What an attitude is measured from.
enum class Reference
{
    Inertial, ///< EME2000
    Rtn,      ///< x radial outwards, y along the track, z along the orbit normal
    Lvlh,     ///< x along the track, y against the orbit normal, z to the body's centre
    Scenario, ///< the one that suits the spacecraft: see fitting()
};
/// `scenario`, `rtn` or `lvlh`; any other name: EME2000.
Reference referenceNamed(const QString& name);
/// `reference`, and for Reference::Scenario the orbit's axes where the attitude of `craft` follows them, else EME2000.
Reference fitting(Reference reference, const CraftData& craft);

/// The matrix from EME2000 to `reference` at the state `r`, `v`; none where the state spans no orbit plane.
std::optional<Turn> referenceAxes(Reference reference, const Vec3& r, const Vec3& v);

/// One line of a sheet; without a value: a remark.
struct ValueRow
{
    QString name;
    QString value;
    QString unit;
    QString brief{}; ///< the value with fewer digits, for the closed section; empty: only the open one has this row
    double rank = -1.0; ///< how soon the closed card has it, the lowest first; negative: never (firstValues)
    QString group{}; ///< drawn above the row: the first one of a group
    QString note{};  ///< at the right of `group`: what its numbers are measured from
    QString label{}; ///< drawn in place of the name, under a `group` that says the rest: in the open section
    bool words = false; ///< the value is a text
};

/// The values of a spacecraft's orbit, its attitude or its systems: a section of the card in the view, closed with the few rows
/// that have a `brief`, or open with all of them (decision VAL-9).
struct ValueSheet
{
    QString title;
    QString frame; ///< what the numbers are measured from
    std::vector<ValueRow> rows;
    QString key{};     ///< the switch that opens it (MissionView::setToggle)
    QString heading{}; ///< the title as it is drawn
    QString note{};    ///< at the right of the heading
    QString help{};    ///< the tooltip
    bool open = false;
    bool remark = false; ///< it only says that there is nothing to show

    /// Whether there is more to see than the closed section shows.
    bool more() const;
};

ValueSheet orbitSheet(const MissionData& data, std::size_t craft, std::size_t frame);
ValueSheet attitudeSheet(const MissionData& data, std::size_t craft, std::size_t frame, Reference reference);
/// What the spacecraft's equipment does: ground contact, battery, data, burns and more, as the run has it.
ValueSheet systemsSheet(const MissionData& data, std::size_t craft, std::size_t frame);

/// Leaves a `brief` to the `most` rows with the lowest ranks in all `sheets`, so that the closed card stays short
/// (decision VAL-10). Yaw, pitch and roll stay or go together.
void firstValues(std::vector<ValueSheet>& sheets, std::size_t most);

} // namespace sms
