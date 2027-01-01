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
// The orbit's initial condition (OrbitIC): one of four kinds, each with fields of its own.

#include "pages.h"

#include "form.h"
#include "measures.h"
#include "number_field.h"

#include <QLabel>
#include <QLineEdit>
#include <QStackedWidget>

namespace sms {

namespace {

void
classicalElements(Form& form)
{
    form.fact("Frame",
              "EME2000 (SPICE J2000), central body, at the scenario epoch (UTC)",
              "The osculating Keplerian elements are given in the inertial frame N: Earth mean equator and equinox of "
              "J2000 (SPICE J2000), centred on the scenario's central body, at the scenario epoch. Around another "
              "central body than the Earth, Element plane can refer the angles to the body's own equator instead.");
    QLabel* body = form.note({}, "element_frame note");
    body->setProperty("tone", "caution");
    body->hide();
    // The app names the body of the second one, and shows the row around another body than the Earth.
    form.choice(
        "element_frame",
        "Element plane",
        { { "eme2000", "Earth's equator (EME2000)" }, { "body_equator", "Earth's equator at the epoch" } },
        "The plane the inclination, RAAN and argument of periapsis are measured from. Earth's equator (EME2000) is "
        "the default for every central body. The body's equator takes its IAU rotation pole at the scenario epoch, "
        "with the RAAN counted from where that equator crosses Earth's. Switching converts the elements, so the "
        "orbit itself does not move.");
    form.hint({}, "element_frame status")->hide();
    form.number(
        "semi_major_axis_km",
        "Semi-major axis [km]",
        { 1, 1e7, 3, 10, 7000 },
        "Half the distance across the orbit's long axis, measured from Earth's center – sets the orbit's SIZE and, "
        "by Kepler's third law, its PERIOD. Bigger = slower, longer orbit (e.g. ~6778 km is a ~400 km-altitude LEO "
        "with a ~92.6 min period; ~42164 km is geostationary, one orbit per sidereal day).");
    form.number("eccentricity",
                "Eccentricity [-]",
                { 0, 0.999999, 6, 0.001 },
                "How far from circular the orbit is. 0 = perfectly circular (constant altitude). Closer to 1 = a more "
                "stretched ellipse (low, fast periapsis; high, slow apoapsis). Values at or above 1 describe an "
                "escape/hyperbolic trajectory, not a closed orbit, so this field is capped below 1.");
    form.number(
        "inclination_deg",
        "Inclination [deg]",
        { 0, 180, 4 },
        "Tilt of the orbit plane relative to Earth's mean equator of J2000 (EME2000), or, around another body with "
        "Element plane set to its equator, to that body's equator. 0° = equatorial (orbits directly above the "
        "equator); 90° = polar (passes over both poles); around 97-98° at low altitude gives a Sun-synchronous "
        "orbit (see the RAAN field below) that revisits the same local solar time on every pass.");
    form.slot("inclination_deg mark");
    form.button("inclination_deg compute",
                "Compute Sun-sync inclination for this altitude",
                "Overwrites Inclination above with the value whose J2 secular nodal regression rate matches the "
                "Sun's own apparent motion, computed from the Semi-major axis and Eccentricity above "
                "(engine.orbit_design.sun_synchronous_inclination_deg()). It leaves out that the Earth's axis has "
                "moved since 2000: in 2030 the local time can drift by up to half an hour a year. Orbit › Orbit "
                "design includes it.");
    auto* ltan = new NumberField(0, 24, 10.5, 2, "h LTAN");
    ltan->setSingleStep(0.5);
    ltan->setMaximumWidth(kNumberWidth);
    ltan->setToolTip(
        "Local time of ascending node (24h clock), in local mean solar time (the mean Sun, as LTAN is usually "
        "given) – 10.5 (10:30 AM) is the most common real choice for an Earth-observation/commercial smallsat.");
    form.give("raan_deg ltan", ltan);
    form.button(
        "raan_deg compute",
        "Compute RAAN for LTAN...",
        "Overwrites RAAN below with the value that puts this orbit's ascending node at the local time of ascending "
        "node (LTAN) entered here, at this scenario's own epoch: the mean Sun's right ascension in EME2000 (J2000) "
        "+ 15°/h × (LTAN − 12 h) (engine.orbit_design.raan_for_ltan_deg()).",
        ltan);
    form.number(
        "raan_deg",
        "RAAN [deg]",
        { 0, 360, 4 },
        "Right ascension of the ascending node – rotates the WHOLE orbit plane around Earth's spin axis, fixing "
        "where (in inertial space) the spacecraft crosses the equator heading north. Combined with inclination, "
        "this sets which longitudes the ground track passes over and, for a Sun-synchronous orbit, the local time "
        "of day those passes happen at.");
    form.slot("raan_deg mark");
    form.number(
        "arg_periapsis_deg",
        "Argument of periapsis [deg]",
        { 0, 360, 4 },
        "Argument of periapsis – rotates the ellipse's long axis WITHIN its own orbit plane, fixing where in the "
        "orbit the closest approach to Earth (periapsis) falls relative to the ascending node. Has no effect for a "
        "circular orbit (eccentricity 0), since a circle has no distinct closest point.");
    form.numberOf(
        "anomaly_type",
        { { "true", "True anomaly [deg]", "true_anomaly_deg" }, { "mean", "Mean anomaly [deg]", "mean_anomaly_deg" } },
        "How the spacecraft's starting position ALONG the orbit (below) is specified. True anomaly is the real "
        "geometric angle from periapsis – easiest to visualize. Mean anomaly is a fictitious angle that increases "
        "at a constant rate over one orbit – easier for picking an exact starting TIME offset, but not the same "
        "number as true anomaly except in a circular orbit. Switching this does NOT convert the typed value below "
        "(the two scales aren't numerically close in general); it resets it to 0 to avoid a silently wrong "
        "carry-over.",
        "deg",
        { 0, 360, 4 },
        "Where the spacecraft starts along the orbit at the epoch, as the angle type selected on the left. 0° = "
        "starting exactly at periapsis (closest approach).");
}

void
cartesianState(Form& form)
{
    form.fact(
        "Frame",
        "EME2000 (SPICE J2000), central body, at the scenario epoch (UTC)",
        "The position and velocity are given in the inertial frame N: Earth mean equator and equinox of J2000 "
        "(SPICE J2000), centred on the scenario's central body, at the scenario epoch. This is so for every "
        "central body: around Mars, the Moon or Eros the axes are Earth's equator and equinox, not the body's own.");
    const QString position =
        "Spacecraft position at the epoch, in the inertial frame EME2000 (SPICE J2000), centred on the central "
        "body frame – not a frame that rotates with Earth, so these numbers don't 'point' at a fixed place on the "
        "ground the way latitude/longitude would. Distance from Earth's center, not altitude above the surface.";
    const QString velocity =
        "Spacecraft velocity at the epoch, in the same Earth-centered inertial frame as the position above. "
        "Position and velocity together fully determine the orbit – get either one wrong and the resulting orbit "
        "can look nothing like what you intended (e.g. a mismatched speed turns a circular orbit into a highly "
        "elliptical, or escaping, one).";
    const Number place{ -1e9, 1e9, 3, 100 }, speed{ -100, 100, 6, 0.1 };
    form.number("position_km[0]", "Position X [km]", { -1e9, 1e9, 3, 100, 7000 }, position);
    form.number("position_km[1]", "Position Y [km]", place, position);
    form.number("position_km[2]", "Position Z [km]", place, position);
    form.number("velocity_km_s[0]", "Velocity X [km/s]", speed, velocity);
    form.number("velocity_km_s[1]", "Velocity Y [km/s]", { -100, 100, 6, 0.1, 7.5 }, velocity);
    form.number("velocity_km_s[2]", "Velocity Z [km/s]", speed, velocity);
}

void
twoLineElement(Form& form)
{
    form.text("tle_line1",
              "TLE line 1",
              "The FIRST of a real satellite's two-line element (TLE) lines – starts with '1', encodes its catalog "
              "number, epoch, and drag term. Copy both lines exactly as published (e.g. from CelesTrak) – a single "
              "changed character produces a garbage or rejected orbit.")
        ->setPlaceholderText("1 25544U 98067A   24001.00000000  .00000000  00000-0  00000-0 0  9990");
    form.text(
            "tle_line2",
            "TLE line 2",
            "The SECOND of the same satellite's two TLE lines – starts with '2', encodes the classical orbital "
            "elements (inclination, RAAN, eccentricity, etc.) at that epoch. Must be the matching second line for the "
            "SAME satellite as line 1 above.")
        ->setPlaceholderText("2 25544  51.6400   0.0000 0000000   0.0000   0.0000 15.50000000000000");
    form.fact(
        "Frame",
        "TEME (SGP4) -> EME2000, propagated to the scenario epoch",
        "SGP4 propagates the TLE from its own epoch to the scenario epoch; the state is then rotated from TEME of "
        "date to EME2000 (IAU 1976/1980).");
    form.fact("TLE epoch", {}, {}, "tle status")->setWordWrap(true);
}

void
librationPoint(Form& form)
{
    form.choice(
        "libration_system",
        "System",
        { { "sun_earth", "Sun-Earth" }, { "earth_moon", "Earth-Moon" } },
        "The three-body system: Sun-Earth (its L1 and L2 are about 1.5 million km from the Earth, toward and away "
        "from the Sun) or Earth-Moon (about 58,000 km and 64,000 km from the Moon). The Sun-Earth system takes the "
        "Earth-Moon barycentre as its smaller body.");
    form.choice("libration_point",
                "Point",
                { { "L1", "L1" }, { "L2", "L2" }, { "L3", "L3" }, { "L4", "L4" }, { "L5", "L5" } },
                "L1 lies between the two bodies, L2 beyond the smaller one and L3 beyond the larger one, on the line "
                "through both. L4 leads the smaller body by 60° on its orbit, L5 trails it.");
    form.choice(
        "libration_family",
        "Orbit family",
        { { "halo", "Halo" },
          { "lyapunov", "Planar Lyapunov" },
          { "lissajous", "Lissajous" },
          { "short_period", "Short-period planar" } },
        "Halo: a three-dimensional periodic orbit around L1 or L2 (as SOHO, JWST and Gaia fly).\n"
        "Planar Lyapunov: a periodic orbit in the plane of the two bodies' orbit, around L1, L2 or L3.\n"
        "Lissajous: a three-dimensional orbit around L1 or L2 that never quite repeats (as WMAP and Planck flew), "
        "with its own in-plane and out-of-plane sizes.\n"
        "Short-period planar: a periodic orbit around L4 or L5 in the plane of the two bodies' orbit.\n"
        "A point offers only the families it has.");
    form.choice("libration_branch",
                "Halo branch",
                { { "north", "Northern" }, { "south", "Southern" } },
                "Halo only: northern puts the orbit's largest out-of-plane distance above the plane of the two bodies' "
                "orbit (toward their orbit's angular momentum), southern below it.");
    form.number(
        "libration_amplitude_km",
        "Amplitude [km]",
        { 1, 3.7e7, 1, 1000, 300000 },
        "The orbit's size: for a halo or a Lissajous orbit its largest distance from the point out of the plane of "
        "the two bodies' orbit, for a planar Lyapunov orbit its largest distance from the point along the line "
        "through both bodies, for a short-period orbit its largest distance from the point. At the bodies' mean "
        "distance; the run scales it with their real distance at the epoch.");
    form.number(
        "libration_y_amplitude_km",
        "In-plane amplitude [km]",
        { 1, 3.7e7, 1, 1000, 300000 },
        "Lissajous only: the orbit's largest distance from the point in the plane of the two bodies' orbit, across "
        "the line through both.");
    form.number(
        "libration_phase_deg",
        "Start phase [deg]",
        { 0, 360, 2, 10 },
        "Where on the orbit the spacecraft starts, as a fraction of one period in degrees: 0° is where the orbit "
        "crosses the plane through the two bodies, perpendicular to their orbit, on the side away from the smaller "
        "body; 180° is half a period later. Around L4 and L5, 0° is where the orbit is farthest from the point. "
        "Lissajous: the phase of the in-plane motion at the start.");
    form.number("libration_z_phase_deg",
                "Out-of-plane phase [deg]",
                { 0, 360, 2, 10 },
                "Lissajous only: the phase of the out-of-plane motion at the start. 0° starts at the largest distance "
                "above the plane, 90° crossing it downward.");
    form.hint(
        "SpaceMissionStudio finds the orbit in the circular restricted three-body problem (Richardson's "
        "third-order guess and Howell's differential correction; a Lissajous orbit by multiple shooting over four "
        "revolutions) and starts it on the real Sun's and Moon's positions at the scenario epoch. The run needs "
        "the Earth as central body and the Sun (Sun-Earth) or the Moon (Earth-Moon) as third body. These orbits "
        "are unstable: without station keeping the spacecraft leaves the orbit, typically within one revolution. "
        "Orbits around L4 and L5 are stable.");
    form.fact("Frame",
              "Rotating frame of the two bodies -> EME2000 (Earth-centred) at the scenario epoch",
              "The orbit is computed in the frame that turns with the two bodies; the start state is put into EME2000 "
              "(SPICE J2000) with the Sun's and Moon's states from DE430.")
        ->setWordWrap(true);
    form.on("libration_family", [&form](const QJsonValue& family) {
        const bool lissajous = family == QJsonValue("lissajous");
        form.field("libration_branch")->setEnabled(family.toString("halo") == "halo");
        form.setRowVisible("libration_y_amplitude_km", lissajous);
        form.setRowVisible("libration_z_phase_deg", lissajous);
    });
}

} // namespace

void
orbitPage(Form& form, const PageContext&)
{
    QStackedWidget* kinds = form.stack("kinds");
    form.stackPage();
    classicalElements(form);
    form.stackPage();
    cartesianState(form);
    form.stackPage();
    twoLineElement(form);
    form.stackPage();
    librationPoint(form);
    form.on("type", [kinds](const QJsonValue& type) {
        const QStringList names{ "classical_elements", "cartesian", "tle", "libration_point" };
        kinds->setCurrentIndex(static_cast<int>(std::max<qsizetype>(0, names.indexOf(type.toString()))));
    });
}

} // namespace sms
