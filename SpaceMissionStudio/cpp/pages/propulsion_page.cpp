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
// The spacecraft page Orbit control and propulsion.

#include "number_list.h"
#include "pages.h"
#include "spacecraft_tables.h"

#include "form.h"

namespace sms {

namespace {

// The inputs of the delta-V and propellant budget, as ESA's guideline AD10 (EOP-FM/2024-07-177) has them.
void
propellantBudget(Form& form)
{
    const QString budget = "propellant_budget.";
    const auto angle = [&](const char* name, const QString& label) {
        form.number(budget + name, label, { 0, 89.9, 2 });
    };
    const auto efficiency = [&](const char* name, const QString& label) {
        form.number(budget + name, label, { 0.01, 1, 3, 0.01, 1 });
    };
    const auto deltaV = [&](const char* name, const QString& label) {
        form.number(budget + name, label + " [m/s]", { 0, 1e4, 2 });
    };
    const auto deltaVOfRun = [&](const char* name, const QString& label) {
        form.numberUnless(budget + name, label + " [m/s]", "From the last run", { 0, 1e5, 2 });
    };

    form.optional("propellant_budget", "Delta-V and propellant budget (ESA AD10)");
    form.number(budget + "mission_years", "Mission duration [y]", { 0.1, 30, 2, 1, 5 });
    form.check(budget + "dry_mass_includes_margin", "Dry mass already includes margins");
    form.number(budget + "system_margin_fraction",
                "System margin on dry mass [%]",
                { .minimum = 0, .maximum = 99, .decimals = 2, .initial = 15, .scale = Scale::Percent },
                "AD10 Sec. 5.10: 15% when no other margin policy applies. Shown in %, saved as a fraction "
                "(system_margin_fraction).");
    form.number(budget + "tank_capacity_kg",
                "Tank capacity [kg]",
                { 0, 1e5, 3 },
                "Maximum propellant load: the residual (1%) and uncertainty (2%) are taken from it. 0: the budget's "
                "own total.");
    form.number(budget + "isp_s",
                "Specific impulse [s]",
                { .minimum = 0, .maximum = 1e5, .decimals = 1, .special = "orbit thruster's", .specialIsNull = true });
    angle("thrust_angle_deg", "Thrust angle [deg]");
    angle("misalignment_deg", "Misalignment [deg]");
    efficiency("plume_efficiency", "Plume efficiency");
    efficiency("modulation_efficiency", "Modulation efficiency");

    form.heading("Beginning of life");
    form.number(budget + "injection_sma_error_km", "Injection error (2-sigma): a [km]", { 0, 1e4, 2 });
    form.number(budget + "injection_eccentricity_error", "Injection error: e vector", { 0, 0.5, 5, 0.001 });
    form.number(budget + "injection_inclination_error_deg", "Injection error: inclination [deg]", { 0, 90, 3, 0.1 });
    deltaV("injection_raan_delta_v_m_s", "RAAN / local time correction");
    deltaV("orbit_acquisition_delta_v_m_s", "Orbit acquisition");

    form.heading("Operations");
    deltaV("transfer_delta_v_m_s", "Orbit transfers");
    deltaVOfRun("in_plane_control_delta_v_m_s", "In-plane orbit control");
    deltaVOfRun("out_of_plane_control_delta_v_m_s", "Out-of-plane orbit control");
    deltaVOfRun("formation_delta_v_m_s", "Formation keeping");
    form.number(budget + "collision_avoidance_count",
                "Collision avoidances",
                { 0, 1e4, 1 },
                "Collision avoidances over the mission, e.g. from ESA's DRAMA; the budget counts four times as many "
                "(AD10 Sec. 5.6).");
    form.number(budget + "attitude_thruster_propellant_kg",
                "Thruster attitude control [kg]",
                { 0, 1e4, 3 },
                "Attitude control by thrusters; the budget doubles it (AD10 Sec. 5.6).");
    form.number(budget + "hall_thruster_ignition_kg", "Hall thruster ignitions [kg]", { 0, 1e4, 3 });

    form.heading("End of life");
    form.choice(budget + "disposal",
                "Disposal",
                { { "uncontrolled_reentry", "Uncontrolled re-entry (lower perigee)" },
                  { "controlled_reentry", "Controlled re-entry" },
                  { "graveyard", "Graveyard orbit (GEO)" },
                  { "none", "None" } });
    form.number(budget + "disposal_lifetime_years",
                "Lifetime after disposal [y]",
                { 0.1, 25, 2, 1, 5 },
                "Orbit lifetime after the disposal burn: 5 years under ESA's LEO rule.");
    form.number(budget + "clearance_sma_drop_km",
                "Clearance (lower a by) [km]",
                { 0, 1e3, 2 },
                "Drop out of the operational orbit first; AD10 suggests >= 5 km in formation.");
    deltaV("controlled_reentry_delta_v_m_s", "Controlled re-entry: earlier burns");
    deltaV("controlled_reentry_last_burn_m_s", "Controlled re-entry: last burn");
}

} // namespace

void
propulsionPage(Form& form, const PageContext& context)
{
    form.optional("station_keeping",
                  "Station keeping (altitude maintenance, delta-V + fuel tracking)",
                  "Checking this ON adds an automatic controller that fires a low-thrust reboost burn whenever this "
                  "spacecraft's altitude decays too far below target, holding it there and tracking the "
                  "delta-V/propellant spent doing so. Needs something to actually be shrinking the orbit to have any "
                  "visible effect – turn on 'Enable atmospheric drag' above too, or this will simply never fire.");
    form.number("station_keeping.target_altitude_km",
                "Target altitude [km]",
                { 0.001, 1000000, 3, 10, 500 },
                "Altitude above the central body's surface this controller tries to hold the spacecraft at, once decay "
                "has pulled it down by the deadband below.");
    form.number("station_keeping.deadband_km",
                "Deadband below target [km]",
                { 0.001, 100000, 3, 0.5, 1 },
                "How far altitude is allowed to decay below the target before a reboost burn starts (simple "
                "deadband/hysteresis control, not a continuous correction). Smaller = more frequent, smaller burns; "
                "larger = the orbit sags further between burns, closer to sawtooth decay/reboost.");
    form.number("station_keeping.thrust_n",
                "Reboost thrust [N]",
                { 1e-06, 10000, 6, 0.001, 0.01 },
                "Reboost thruster's thrust level while actively firing (prograde, along the velocity direction). "
                "Higher thrust restores altitude faster but burns propellant faster for the same delta-V (see Isp "
                "below for the actual trade).");
    form.number("station_keeping.isp_s",
                "Reboost thruster Isp [s]",
                { 1, 100000, 1, 10, 1500 },
                "Specific impulse – the thruster's propellant efficiency (effective exhaust velocity / g0). Higher Isp "
                "means less propellant burned for the same delta-V (~1500-2000 s is typical for an electric thruster; "
                "~200-300 s for chemical).");
    form.number("station_keeping.propellant_kg",
                "Propellant available [kg]",
                { 0, 100000, 3, 0.1, 2 },
                "Propellant mass available at the epoch, burned down by the rocket equation as reboost burns fire. "
                "Once depleted, this controller stops firing and the orbit is free to decay – watch for that in "
                "Results if the run is long enough.");
    form.number("station_keeping.eclipse_sunlit_threshold",
                "Eclipse sunlit threshold [-]",
                { 0.001, 1, 4, 0.01, 0.99 },
                "The real simulated shadow (eclipse) factor must be at or above this before a reboost burn is allowed "
                "to fire – a stand-in for a solar-electric bus that can't run its thruster off battery alone during "
                "eclipse. 1.0 = must be in full sunlight; lower values tolerate partial shadow (e.g. penumbra).");
    form.number("station_keeping.min_on_time_s",
                "Minimum thruster on-time [s]",
                { 0, 86400, 1, 10, 0 },
                "Shortest firing this thruster can make [s] – its minimum impulse bit is thrust x this. A firing, once "
                "started, always lasts at least this long; a correction needing less than half of one minimum firing "
                "is skipped, and one needing more is rounded up to it. 0 = an ideal thruster. Also applies to "
                "phasing-keeping burns on this spacecraft (same thruster). Electric thrusters are typically minutes, "
                "cold-gas/chemical ones milliseconds.");
    form.check("station_keeping.eccentricity_neutral_burns",
               "Eccentricity-neutral burns",
               "Skips just enough sunlit arc that a long, eclipse-interrupted burn doesn't change the orbit's "
               "eccentricity (without this, a 15 km reboost of the formation template changed it by ~1e-3, more than "
               "doubling it). Burns take longer, for the same delta-V.");

    form.optional("geo_station_keeping",
                  "GEO station keeping (east-west and north-south boxes)",
                  "Keeps a geostationary satellite in its slot: along-track burns hold the longitude in its box, burns "
                  "at the nodes keep the inclination under the limit. Earth only; replaces station keeping.");
    form.number("geo_station_keeping.target_longitude_deg",
                "Slot longitude (east) [deg]",
                { -180, 360, 3, 1, 10 },
                "East longitude of the slot.");
    form.number("geo_station_keeping.longitude_deadband_deg",
                "Longitude box half-width [deg]",
                { 0.001, 5, 3, 0.01, 0.05 },
                "Half-width of the longitude box. Smaller = more east-west burns.");
    form.number("geo_station_keeping.inclination_max_deg",
                "Inclination limit [deg]",
                { 0.001, 10, 3, 0.01, 0.05 },
                "A north-south burn fires at the next node once this is passed.");
    form.number("geo_station_keeping.thrust_n", "Thrust [N]", { 0.0001, 1000, 4, 0.5, 1 });
    form.number("geo_station_keeping.isp_s",
                "Thruster Isp [s]",
                { 1, 100000, 1, 10, 220 },
                "~220 s for hydrazine; electric thrusters are 1500 s and more.");
    form.number("geo_station_keeping.propellant_kg", "Propellant available [kg]", { 0, 100000, 3, 1, 50 });

    form.optional("libration_station_keeping",
                  "Libration station keeping (orbits around L1, L2, L3)",
                  "Holds a libration-point orbit: at each planned time the smallest burn after which the orbit's next "
                  "crossing of the rotating x-z plane is square, predicted with the real Earth, Moon and Sun. Needs a "
                  "libration-point orbit around L1, L2 or L3, and the Sun and Moon as gravity bodies.");
    form.number("libration_station_keeping.thrust_n", "Thrust [N]", { 0.0001, 1000, 4, 0.5, 1 });
    form.number("libration_station_keeping.isp_s",
                "Thruster Isp [s]",
                { 1, 100000, 1, 10, 220 },
                "~220 s for hydrazine; electric thrusters are 1500 s and more.");
    form.number("libration_station_keeping.propellant_kg", "Propellant available [kg]", { 0, 100000, 3, 1, 20 });
    form.number("libration_station_keeping.min_delta_v_m_s",
                "Smallest burn [m/s]",
                { 0, 100, 4, 0.01, 0 },
                "A planned burn smaller than this is skipped.");
    form.number("libration_station_keeping.maneuver_interval_days",
                "Burn interval [days]",
                { 0, 365, 2, 1, 0, false, "Automatic", Scale::One, true },
                "Time between planned burns. Automatic: half the time in which the orbit's error grows by a factor of "
                "e (about 12 days on a Sun-Earth L2 halo, about 1 day on an Earth-Moon one).");

    form.optional("constant_thrust",
                  "Constant thrust (continuous, orbit-frame-relative)",
                  "Checking this ON fires a continuous, always-on thruster whose direction is fixed relative to the "
                  "orbit (not a fixed inertial direction, so it doesn't drift as the spacecraft moves) – e.g. a "
                  "constant prograde or out-of-plane push, with its own independent delta-V/propellant budget. Works "
                  "in either simulation mode (no attitude model needed), unlike the station-keeping controller above.");
    form.choice("constant_thrust.frame",
                "Frame",
                { { "VNB", "VNB" }, { "RTN", "RTN" } },
                "VNB: V=velocity direction, N=orbit normal, B=V x N.\nRTN: R=radial (outward), T=N x R (in-plane, ⊥ "
                "R), N=orbit normal.\nRe-evaluated every tick from the spacecraft's current state.");
    form.numbers("constant_thrust.direction",
                 "Direction [-] (3 components, in Frame above)",
                 { -1, 1, 6, 0.1, 1 },
                 { 1, 0, 0 },
                 "Unit vector giving the thrust direction, in the rotating Frame selected above – re-evaluated every "
                 "tick from the spacecraft's current state, so this stays e.g. 'always prograde' rather than drifting "
                 "the way a fixed inertial vector would. [1,0,0] in VNB is pure prograde (raises the orbit); [0,0,1] "
                 "in either frame is pure out-of-plane (changes inclination/RAAN, not altitude).");
    form.number("constant_thrust.thrust_n",
                "Thrust [N]",
                { 1e-06, 10000, 6, 0.001, 0.01 },
                "Constant thrust magnitude, always firing in Direction above.");
    form.number("constant_thrust.isp_s",
                "Thruster Isp [s]",
                { 1, 100000, 1, 10, 1500 },
                "Specific impulse – propellant efficiency (effective exhaust velocity / g0). Higher Isp burns less "
                "propellant for the same thrust/duration.");
    form.number("constant_thrust.propellant_kg",
                "Propellant available [kg]",
                { 0, 100000, 3, 0.1, 2 },
                "Propellant mass available at the epoch – once depleted (by the rocket equation, tracked every tick), "
                "this thruster stops firing on its own.");

    form.optional(
        "phasing_keeping",
        "Phasing keeping (constellation-wide, vs. a chief spacecraft)",
        "Checking this ON holds this spacecraft's along-track spacing from a 'chief' spacecraft at a target distance – "
        "by default via an occasional drift-orbit maneuver (a small, temporary altitude offset, let it drift, then a "
        "restoring burn), or by one of Basilisk's formation-flying control laws (see 'Control law') – useful for "
        "spreading satellites evenly around the SAME orbital plane, e.g. a Walker constellation. REQUIRES 'Station "
        "keeping' above to also be enabled: both share one physical thruster/propellant tank, with altitude-keeping "
        "taking priority if both want to fire on the same tick. While this is on, that station keeping holds altitude "
        "RELATIVE TO THE CHIEF (it mirrors the chief's reboosts; its target altitude is ignored and its deadband is "
        "measured below the chief); with a Basilisk law it never fires on its own, the law follows the chief instead. "
        "Give the chief its own station keeping. Needs a chief spacecraft in the same scenario sharing this one's "
        "orbital plane and altitude.");
    form.name("phasing_keeping.chief_spacecraft",
              "Chief spacecraft",
              context.otherSpacecraft,
              "(add another spacecraft to this scenario first)",
              "The reference spacecraft this one's along-track spacing is measured and held relative to. Must share "
              "this spacecraft's orbital plane and altitude for the measurement to mean anything.");
    form.choice(
        "phasing_keeping.control_law",
        "Control law",
        { { "drift_orbit", "Drift orbit (occasional burns)" },
          { "mean_oe", "Mean orbital elements (Basilisk meanOEFeedback)" },
          { "hill_pd", "Hill-frame PD (Basilisk hillFrameRelativeControl)" } },
        "Drift orbit: a few planned burns when the separation leaves its tolerance.\nMean orbital elements: continuous "
        "feedback on all six mean elements; holds the separation to tens of metres, for far more delta-V (template 05: "
        "3.3 m/s in 90 days against 0.014 m/s for the drift orbit). Earth with J2 only.\nHill-frame PD: holds a fixed "
        "point next to the chief; for close formations (about a kilometre) with enough thrust – it fires all the time "
        "and can diverge if the thruster saturates.\nSee User Manual, 'Formation control laws'.");
    form.edit(
        "phasing_keeping.target_separation_km",
        "Target separation",
        new NumberList(
            { .unit = "km", .minimum = 0, .maximum = 1e6, .decimals = 1, .initial = 100, .item = "Stage" }),
        { .initial = QJsonArray{ 100 },
          .tip = "Along-track distance to hold ahead of the chief. With several stages, the target moves to the next "
                 "one every 'Reconfiguration interval' and holds the last one." });
    form.number("phasing_keeping.reconfiguration_interval_days",
                "Reconfiguration interval [days] (with 2+ stages)",
                { 0, 100000, 2, 1, 90 },
                "How often the target separation advances to the next entry in the list above. Ignored (no effect) "
                "when only one separation is given.");
    form.number(
        "phasing_keeping.tolerance_fraction",
        "Trigger tolerance [-] (fraction of target)",
        { 0.001, 1, 4, 0.01, 0.1 },
        "How far the real separation must drift off target (as a fraction of the current target) before a correction "
        "maneuver starts. Wider = fewer, larger corrections; narrower = tighter formation-keeping at the cost of "
        "firing more often – there's no single right answer, it depends on the mission's own tolerance for drift.");
    form.number("phasing_keeping.restore_tolerance_fraction",
                "Restore tolerance [-] (fraction of target)",
                { 0.001, 1, 4, 0.01, 0.02 },
                "Once a correction is underway, how close to the target counts as 'close enough, stop drifting' and "
                "settle back onto the target orbit – tighter than the trigger tolerance above, since this is the "
                "actual precision the correction aims for.");
    form.number("phasing_keeping.correction_window_days",
                "Correction window [days]",
                { 0.1, 10000, 2, 1, 3 },
                "Target time to null a freshly-triggered phasing error – sets how aggressive the temporary drift-orbit "
                "altitude offset needs to be (a shorter window needs a bigger, faster offset). Delta-V scales roughly "
                "as 1 / window: at ~550 km, closing 50 km takes ~0.13 m/s in 3 days, ~0.38 m/s in 1 day.");
    form.number(
        "phasing_keeping.max_drift_days",
        "Max drift coast [days]",
        { 0.1, 10000, 2, 1, 90 },
        "Safety cap: the drift-orbit coast phase is never allowed to run longer than this, even if the correction "
        "hasn't finished – bounds how long this spacecraft can spend off its nominal orbit at once.");
    form.number("phasing_keeping.max_delta_semi_major_axis_km",
                "Max drift-orbit SMA offset [km]",
                { 0.001, 10000, 4, 0.1, 3 },
                "Safety clamp: the temporary semi-major-axis offset used to drift into position is never allowed to "
                "exceed this – bounds how far the orbit is allowed to change during a correction.");
    form.number(
        "phasing_keeping.mean_oe_gain",
        "Element gain [m^2/s^3 per kg]",
        { 0.001, 1000000000, 1, 500, 2500 },
        "meanOEFeedback's gain on every mean-element error, per kg of spacecraft (the module outputs a force). 2500 "
        "pulls a 5 km error in within a day at 550 km; a tenth of it is slow, ten times it costs more to hold.");
    form.number("phasing_keeping.hill_position_gain",
                "Position gain K [1/s^2]",
                { 1e-12, 1, 7, 1e-06, 2e-06 },
                "Position gain K (same on all three Hill axes). The command is K x position error, so keep it under "
                "the thruster's acceleration for the errors you expect.");
    form.number("phasing_keeping.hill_velocity_gain",
                "Velocity gain P [1/s]",
                { 1e-09, 10, 5, 0.0001, 0.002 },
                "Velocity gain P (same on all three axes); about 2 x sqrt(K) for a well-damped hold.");

    form.optional("roe_formation",
                  "ROE formation (relative orbital elements)",
                  "Checking this ON holds this spacecraft in a formation around a 'chief' spacecraft, given as "
                  "relative orbital elements (ROE): an along-track offset, an ellipse of radial and cross-track motion "
                  "around it, and a relative semi-major axis. A schedule of targets moves the formation, e.g. from an "
                  "approach to a passively safe helix. REQUIRES 'Station keeping' above (it fires that thruster and "
                  "uses its tank) and cannot be combined with 'Phasing keeping'. Needs a near-circular chief "
                  "(eccentricity up to 0.01) around Earth with J2 in the gravity model.");
    form.name("roe_formation.chief_spacecraft",
              "Chief spacecraft",
              context.otherSpacecraft,
              "(add another spacecraft to this scenario first)",
              "The spacecraft the relative orbital elements are measured from.");
    form.choice("roe_formation.control_law",
                "Control law",
                { { "impulsive", "Impulsive burns (planned with the J2 model)" },
                  { "continuous", "Continuous (Basilisk meanOEFeedback)" } },
                "Impulsive burns: when the mean ROE leave their tolerances, a few short burns at planned points of the "
                "orbit (along-track pairs for the relative semi-major axis and eccentricity vector, one cross-track "
                "burn for the inclination vector) and a drift for the along-track offset.\nContinuous: Basilisk's mean "
                "orbital element feedback, which fires most of the time for a tighter hold and more delta-V.");
    auto* targets = new TableEditor(roeTargetTable());
    addSafeFormation(targets);
    const QJsonObject behind{ { "start_day", 0 }, { "roe_m", QJsonArray{ 0, -2000, 0, 0, 0, 0 } } }; // by 2 km
    form.edit("roe_formation.targets", "Targets", targets, { .initial = QJsonArray{ behind } });
    const QList<NumberField*> tolerances =
        form.numbers("roe_formation.tolerance_m",
                     "Tolerances [m]",
                     { 0.001, 1000000, 2, 1, 2 },
                     { 2, 20, 10, 10 },
                     "How far each part of the mean ROE (times the chief's semi-major axis) may stray from the target "
                     "before burns are planned: the relative semi-major axis, the along-track offset, and the size of "
                     "the eccentricity and inclination vector errors."); // ['δa ', 'δλ ', '|δe| ', '|δi| ']
    for (qsizetype k = 0; k < tolerances.size(); ++k)
        tolerances[k]->setPrefix(QStringList{ "δa ", "δλ ", "|δe| ", "|δi| " }[k]);
    form.number("roe_formation.correction_window_days",
                "Correction window [days]",
                { 0.01, 1000, 2, 0.5, 1 },
                "Time to bring the along-track offset back by drifting (a small relative semi-major axis). Shorter "
                "needs a larger drift, capped by 'Max drift' below.");
    form.number("roe_formation.max_drift_m",
                "Max drift [m]",
                { 0.001, 100000, 2, 10, 100 },
                "Largest relative semi-major axis (times the chief's) held while drifting; a larger correction then "
                "takes longer than the window.");
    form.number("roe_formation.max_burn_fraction_of_orbit",
                "Max burn length [-] (fraction of an orbit)",
                { 0.001, 0.5, 3, 0.01, 0.1 },
                "A burn longer than this fraction of an orbit is split over several orbits, so each part stays close "
                "to the impulse it was planned as.");
    form.check("roe_formation.differential_drag",
               "Compensate differential drag",
               "When the two spacecraft feel different drag (different mass, area or drag coefficient), the relative "
               "semi-major axis decays steadily and the along-track offset runs away. With this on, the guidance "
               "measures that decay and sets the relative semi-major axis so the offset swings evenly about its target "
               "between corrections: fewer burns, less delta-V. Twin spacecraft see no decay worth compensating, and "
               "nothing changes for them.",
               true);
    form.number("roe_formation.drag_estimate_window_days",
                "Drag estimate window [days]",
                { 0.1, 100, 2, 0.5, 1 },
                "How far back the decay is measured. Longer smooths the estimate; shorter follows changes in solar "
                "activity sooner. It is used once four orbits of data are in.");
    form.number("roe_formation.continuous_gain",
                "Element gain [m^2/s^3 per kg]",
                { 0.001, 1000000000, 1, 5000, 25000 },
                "meanOEFeedback's gain on every mean-element error, per kg of spacecraft, as for phasing keeping's "
                "'Element gain'. 25000 holds a few-hundred-metre formation within a few metres; phasing keeping's 2500 "
                "lets metre-scale errors grow to tens of metres.");
    form.number("roe_formation.target_refresh_s",
                "Target refresh [s]",
                { 1, 100000, 1, 60, 600 },
                "How often the element target is recomputed from the chief's mean elements, which J2 turns.");

    form.optional(
        "fuel_tank",
        "Fuel tank (real propellant depletion for thrusters)",
        "Checking this ON adds a real Basilisk fuel-tank state effector: any 'thruster' actuator on this spacecraft "
        "draws propellant from it as it fires, and the spacecraft's own simulated mass (and center of mass, since the "
        "tank has a position) decreases as the tank drains – unlike station-keeping/constant-thrust's own simplified "
        "propellant bookkeeping above, this feeds back into the real simulated dynamics. REQUIRES a 'thruster' "
        "actuator configured in the Sensors and actuators section.");
    form.number("fuel_tank.propellant_mass_kg",
                "Propellant mass [kg]",
                { 0, 1000000, 3, 1, 10 },
                "Propellant mass actually loaded in the tank at the epoch.");
    form.number("fuel_tank.max_propellant_mass_kg",
                "Tank capacity [kg]",
                { 1e-06, 1000000, 3, 1, 20 },
                "The tank's physical capacity – must be at least as large as the propellant mass above (you can load a "
                "partially-full tank, never more than it can hold).");
    form.numbers("fuel_tank.tank_position_b_m",
                 "Tank position r_TB_B [m] (body frame B)",
                 { -1000, 1000, 3, 0.1, 0 },
                 { 0, 0, 0 },
                 "Where the tank physically sits, in the spacecraft body frame (origin at the body reference point). "
                 "As the tank drains, the spacecraft's real center of mass shifts slightly toward or away from this "
                 "position – usually a small effect, more noticeable for a large tank far from the body's own center.");

    propellantBudget(form);
    form.finish();

    // Only the chosen control law's own settings are shown.
    form.on("phasing_keeping.control_law", [&form](const QJsonValue& value) {
        const QString law = value.toString("drift_orbit");
        for (const char* name : { "tolerance_fraction",
                                  "restore_tolerance_fraction",
                                  "correction_window_days",
                                  "max_drift_days",
                                  "max_delta_semi_major_axis_km" })
            form.setRowVisible(QString("phasing_keeping.") + name, law == "drift_orbit");
        form.setRowVisible("phasing_keeping.mean_oe_gain", law == "mean_oe");
        form.setRowVisible("phasing_keeping.hill_position_gain", law == "hill_pd");
        form.setRowVisible("phasing_keeping.hill_velocity_gain", law == "hill_pd");
    });
    form.on("roe_formation.control_law", [&form](const QJsonValue& value) {
        const bool impulsive = value.toString("impulsive") == "impulsive";
        for (const char* name : { "tolerance_m",
                                  "correction_window_days",
                                  "max_drift_m",
                                  "max_burn_fraction_of_orbit",
                                  "differential_drag",
                                  "drag_estimate_window_days" })
            form.setRowVisible(QString("roe_formation.") + name, impulsive);
        form.setRowVisible("roe_formation.continuous_gain", !impulsive);
        form.setRowVisible("roe_formation.target_refresh_s", !impulsive);
    });
    form.on("roe_formation.differential_drag", [&form](const QJsonValue& value) {
        form.field("roe_formation.drag_estimate_window_days")->setEnabled(value.toBool(true));
    });
}

} // namespace sms
