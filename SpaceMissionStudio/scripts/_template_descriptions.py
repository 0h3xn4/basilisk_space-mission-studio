#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#

"""User-facing descriptions of the bundled templates, keyed by template
number.

A real user called the old ones "just awful UI/UX": up to 7,000
characters of prose, mixing in development audit history, class names and
verification notes. Each is now a short summary plus "What to look at" /
"Try changing" bullets (and "Note" or "Limitations" where it matters),
written for someone using the app. Development history lives in
HISTORY.md and the generator's own comments, not here.

Format, rendered by ``gui.load_scenario_widget``: paragraphs separated by
a blank line; a paragraph whose first line ends with ":" is a heading,
and lines starting with "- " are bullets.
"""

DESCRIPTIONS = {
    "01": """\
A single spacecraft in a circular low-Earth orbit around a point-mass Earth: no perturbations and no \
attitude. The "hello world" of orbital mechanics. (The inclination is a Sun-synchronous one, but without \
Earth's oblateness the orbit plane does not actually turn to follow the Sun.)

What to look at:
- sat-1.position_N traces a perfect circle.
- The period matches Kepler's third law: about 92.6 minutes, so one day is ~15.5 orbits.

Try changing:
- Semi-major axis: higher means a slower orbit and a longer period.
- Inclination: watch the orbit tilt in Results › 3D View.
- Eccentricity: see template 02 for an elliptical orbit.""",

    "02": """\
An eccentric (e = 0.7), transfer-like orbit with Earth's oblateness (degree-10 gravity) and Sun and Moon \
gravity. Drag is off, so the gravity effects stand out.

What to look at:
- sat-1.orbit_elements_mean.arg_periapsis and .raan: Earth's oblateness turns the perigee about \
+0.5 deg/day and the orbit plane about -0.3 deg/day (small next to the orbit itself in position_N).
- sat-1.velocity_N: much faster at periapsis than at apoapsis.

Try changing:
- Spherical-harmonics degree 0, for the unperturbed orbit.
- Only the Moon, or only the Sun, as third body, to isolate each effect.

Note:
- Keep the 1 s time step: a coarser step adds error to the harmonics gravity.""",

    "03": """\
A 500 kg geostationary satellite in the 10 deg E slot, kept there the way real GEO satellites are: \
east-west burns hold its longitude within +/-0.05 deg, north-south burns keep its inclination under \
0.05 deg. Sun and Moon gravity, solar radiation pressure and Earth's gravity field all push it out.

What to look at:
- geo-sat-1.geo_station_keeping.longitude: the one-day fit drifts across the box on a parabola, and a \
small along-track burn (0.05-0.1 m/s) turns it back at each edge -- 4 in 45 days.
- geo-sat-1.geo_station_keeping.inclination: Sun and Moon tilt the orbit ~0.0025 deg/day; at 0.05 deg a \
~2 m/s burn at a node takes it back to ~0.013 deg -- 2 in 45 days.
- Orbit > Delta-V and propellant after the run: 15 years take about 550 m/s and 145 kg, 500 m/s of it north-south, \
and 9 m/s to a graveyard orbit 253 km up.
- Power > Power budget: 19 items in three modes; in service 1.69 kW, 2.39 kW at the source with margins.

Try changing:
- Target longitude: near 75 E or 255 E (the stable points) east-west burns become rare; near 165 E or \
345 E they come often.
- The box sizes: halving the longitude box roughly halves the time between east-west burns.

Limitations:
- The box holds the day-averaged longitude. Its daily wobble from eccentricity (~+/-0.01 deg here, \
~+/-0.03 deg after 3 months) is not controlled.""",

    "04": """\
A 6-satellite Walker delta constellation (2 planes of 3, phasing factor 1) at 700 km and 53 deg, with full \
perturbations: degree-80 gravity, Sun and Moon, drag and radiation pressure. Stations in Berlin and \
Santiago de Chile.

What to look at:
- Results › 3D View: the planes and their satellites, or each satellite's position_N.
- The Timeline: about 33 passes a day at each station, a satellite in view about a fifth of the day, the \
longest wait about 3 h.
- The planes are 180 deg apart in RAAN; satellites are evenly spaced in a plane, offset between planes by \
the phasing factor.

Try changing:
- Satellite count, planes or phasing factor: regenerate with Scenario › Spacecraft, Generate Walker \
constellation....

Note:
- Drag uses real space weather; 2030 is NASA MSFC's 50th-percentile prediction. For an ESA AD10 \
operations budget, set Solar activity to Conservative (MSFC 95th) in Propagation setup.
- Cd 3.0: AD10's operations value.""",

    "05": """\
Two spacecraft in Sun-synchronous orbits, with follower-1 holding 50 km ahead of chief-1 for 90 days. The \
chief holds its altitude; the follower mirrors the chief's reboosts and fires small along-track burns when \
the separation drifts out of tolerance.

What to look at:
- follower-1.phasing_keeping.separation_error and .relative_semi_major_axis.
- The separation drifts slowly and reaches the edge of its 10% band around day 20; one correction turns \
it round within a day, never more than 0.2 km outside.
- It then stays within 45-54 km, for ~0.014 m/s in all.

Try changing:
- Target separation (a list of values steps through a schedule).
- Correction window: shorter is faster but costs more delta-V (roughly 1 / window).
- Tolerance: tighter triggers corrections sooner.
- follower-1's starting mean anomaly, to begin off target.
- Duration: under ~20 days no correction fires; the maximum is 100 days.""",

    "06": """\
A spacecraft pointing at nadir, starting tipped away from it with a small body rate. There are no sensors, \
wheels or thrusters: the control torque is applied ideally, so this shows only the pointing concept. Template 07 \
adds real hardware.

What to look at:
- Results › 3D View: the spacecraft swings onto nadir and holds it, and drives turn its two solar wings to the Sun.
- sat-1.solar_array.wing-1.sun_angle: 17 deg once it holds nadir, the Sun's angle to the orbit plane, which one drive \
axis cannot take out.

Try changing:
- Pointing mode: velocityPoint (along the velocity) or inertial3D (fixed in space).
- The initial attitude tip.""",

    "07": """\
The realistic counterpart to 06: a 150 kg microsatellite with catalog flight hardware (star tracker, \
gyro, six sun sensors, magnetometer, four wheels in a pyramid, cells, battery). The flight software \
sees the sensors' errors, not the truth. Sun-safe pointing, full perturbations and Earth's albedo.

What to look at:
- Scenario › sat-1 › Sensors and actuators: the ASTRO APS, ARIETIS-NS, SS200, MM200 and VRW-D-6 values.
- sat-1.rw_speeds: up to about 350 RPM as the four wheels absorb the turn to the Sun.
- sat-1.sun_heading_body: +Z within about 1.2 deg of the Sun after 5 min. The rest is the sun \
sensors' error that the flight software is given (sat-1.navigation_error.sun_heading).
- sat-1.battery_charge and sat-1.battery_net_power: charging to full in sunlight, then about 20 Wh \
used at the 35 W bus load in the 35 min eclipse.

Try changing:
- Untick Navigation error: the pointing becomes exact, which no real spacecraft is.
- Remove one wheel: the other three still control all three axes.
- Pointing mode locationPointing at a ground station (add a station first).""",

    "57": """\
A spacecraft whose controller you choose. The satellite of template 07 starts 110 deg away from the Sun and turns \
to it with a steering law: no body axis turns faster than 0.3 deg/s, so that a star tracker keeps its stars.

What to look at:
- Scenario › sat-1 › Attitude › Controller: Steering law (MRP) with a rate servo, and its largest rate.
- sat-1.body_rate_omega_BN_B: up to 0.28 deg/s about an axis, and more than 0.25 deg/s from 67 s to 275 s.
- sat-1.sun_heading_body: +Z within 2 deg of the Sun after 9 min.
- Attitude › Controller test: the same turn with this controller and with others, side by side.

Try changing:
- Controller MRP feedback (standard): the Sun is reached in 5 min, but the body turns at 1.8 deg/s and the wheels \
spin up to 460 RPM instead of 92.
- Largest rate 0.15 deg/s: the turn takes 14 min.
- Controller Steering law (shortest turn): the same limit on the rate, with the wheels up to 72 RPM.""",
    "58": """\
A satellite that your own flight software in C flies. The app writes the code for you: it stops the tumble after the \
separation with the torque rods, turns the solar cells to the Sun, points at the Earth on command, and goes back to \
the Sun when the star tracker fails.

Fly it:
- Save the scenario. Then, in Software › Firmware, click Create Starter Files, Build and Fly in SIL Mode... The app \
needs a C compiler on your computer.
- Run on its own uses the app's flight software, not the C code.

What to look at, in Software › SIL runs, tab Residuals, under Flight software:
- Debug value mode: 0 (detumble) until 39 min, then 1 (Sun), 2 (Earth) at 60 min, 1 at 91 min when the star tracker \
has failed for a minute, and 2 again at 120 min.
- Debug value target_error_deg: below 0.1 deg 10 min after the first command to point at the Earth.
- The three pass or fail criteria at the top: the pointing error stays below 0.02 deg, the limit is 0.1 deg.

Try changing:
- mission_config.h, SLEW_RATE_MAX_RAD_S to 0.0105, then Build: the turn to the Earth takes 5 min.
- mission_config.h, DETUMBLE_END_RAD_S to 0.01745: the detumble ends after 21 min, and the wheels take the rest, up \
to 360 RPM instead of 62.
- Software › SIL criteria, without the fault: it keeps pointing at the Earth.

The code is a simple, readable example. It is not qualified flight software.""",

    "08": """\
Introduces the Mission Sequence: coast, take a snapshot, burn +50 m/s prograde, coast, take another \
snapshot -- instead of one plain propagation.

What to look at:
- Results > Output: the snapshots before and after the burn.
- The orbit turns into an ellipse: apoapsis raised opposite the burn, periapsis unchanged.

Try changing:
- Burn size (bigger raises apoapsis more) or sign (negative lowers it).
- Add a second burn half an orbit later to circularize: a Hohmann transfer.""",

    "09": """\
Template 01's circular orbit as a 20-run Monte Carlo batch: each run's dry mass is drawn from a normal \
distribution, 500 kg +/- 25 kg.

What to look at:
- Run it in Monte Carlo mode (the mode beside Run): Results > Monte Carlo shows every run and their spread.
- Mass barely matters here: with no drag, radiation pressure or burns, mass doesn't change the trajectory.

Try changing:
- Number of runs, or the standard deviation.
- Turn on drag or radiation pressure to make mass matter.
- Add an initial-attitude dispersion (needs full-attitude simulation).""",

    "10": """\
No attitude control, an elongated 500 kg satellite (1 x 1 x 2 m bus: Ixx = 188, Iyy = 186, Izz = 76 kg*m^2) and \
gravity-gradient torque on. Without the torque the spacecraft would stay at its initial attitude; with it, it slowly turns.

What to look at:
- Results › 3D View: the spacecraft drifts away from its starting orientation.
- sat-1.attitude_sigma_BN: moving away from zero, its starting value.

Try changing:
- Inertia: make all three values equal and the torque vanishes.
- Altitude: the torque falls off as 1/r^3.
- Add inertial3D pointing with reaction wheels (see 07) to cancel it.""",

    "11": """\
Attitude control with eight 1 N thrusters on the corners of a 300 kg bus, instead of reaction wheels, \
pointing at a fixed inertial attitude from an initial tip.

What to look at:
- sat-1.thruster_on_time: which thrusters fire, and for how long.
- sat-1.attitude_sigma_BN: from the initial tip to within a few degrees in about 3 minutes, then a small \
limit cycle as the thrusters pulse.

Try changing:
- Thrust per thruster: weaker ones take longer to settle.
- The layout: fewer than 6 well-placed thrusters can't produce torque about every axis.""",

    "12": """\
A 500 kg spacecraft whose four 12 N*m*s reaction wheels start heavily spun up. Eight 1 N thrusters dump \
the excess momentum whenever it passes 9.6 N*m*s, while the wheels stay in control of the attitude.

What to look at:
- sat-1.rw_speeds dropping in sharp steps, one per dump (three in the first 4 minutes).
- sat-1.thruster_on_time: when the dump thrusters fire.

Try changing:
- Dump threshold: lower dumps sooner and more often.
- Initial wheel speeds.
- Remove momentum dumping: the wheel speeds never come down.""",

    "13": """\
The alternative to 12, on a 150 kg microsatellite: four 15 A*m^2 magnetic torque rods and Earth's \
magnetic field continuously steer four reaction wheels toward target speeds (800, 600, 400 and 200 RPM) while the wheels point the spacecraft.

What to look at:
- sat-1.rw_speeds settling smoothly near the targets over ~2 hours (within ~0.6 RPM), not in steps.

Try changing:
- Wheel speed biases: the target speeds.
- Gain: larger reacts faster but can overshoot.
- Inclination: a near-equatorial orbit sees a weaker field and converges more slowly.""",

    "14": """\
Sun-safe pointing driven by an estimated Sun direction: eight coarse sun sensors feed a weighted \
least-squares estimator, instead of using the true direction.

What to look at:
- sat-1.sun_heading_body_estimated settling near [0, 0, 1] as the +Z axis turns to the Sun.
- Earth's shadow, minutes 10 to 44: every sensor reads zero, the estimate drops to [0, 0, 0] and the spacecraft \
holds its attitude.
- Out of the shadow, the estimate is back at once.
- Accuracy depends on how many sensors are lit, as on real hardware.

Try changing:
- The sensors' field of view: narrower means fewer lit sensors and a worse estimate.
- Turn off "Estimate Sun heading from coarse sun sensors" to compare with the true direction.
- Turn on "Reflected sunlight on the sun sensors" (gravity): Earth's albedo pulls the estimate about 16 deg \
off the Sun, up to 27 deg, and +Z follows it.""",

    "15": """\
The spacecraft's +Z axis stays pointed at the Moon for the whole run, about three-quarters of an orbit \
(locationPointing with a celestial target).

What to look at:
- Results › 3D View: the attitude keeps changing as both the spacecraft and the Moon move.

Try changing:
- Target body: the Sun, a farther and slower target.
- The pointing axis, to aim a different face.""",

    "16": """\
A Mission Sequence step that solves for the burn: lambert_transfer finds the delta-V that reaches a target \
position after a set time of flight, then applies it.

What to look at:
- Results > Output: after the time of flight, the position sits at the target [-6578000, 0, 0] m, \
within about 2 m (the solver accepts up to 500 m).

Try changing:
- Target position or time of flight (too short a time is rejected with a clear error).
- Coast to burn point: shorten it to 10 s and the path dips below Earth's surface, so the minimum \
orbit radius check rejects it.""",

    "17": """\
Template 11's eight-thruster attitude control with a real fuel tank: propellant runs down as the \
thrusters fire, and the centre of mass shifts with it.

What to look at:
- sat-1.fuel_mass_remaining with sat-1.thruster_on_time: about 19 g of the 0.5 kg drains while the \
attitude settles (the first 3 minutes); after that short pulses use about 2 g more.

Try changing:
- Propellant below ~0.01 kg, to run dry mid-manoeuvre.
- Thruster specific impulse: lower uses more propellant for the same correction.""",

    "18": """\
The LEO counterpart to 03: a 400 km satellite holding its altitude against atmospheric drag with a 1 km \
deadband. Radiation pressure is off, to isolate drag.

What to look at:
- leo-sat-1.station_keeping.altitude and .propellant_remaining: each reboost, and the propellant it costs over \
14 days; compare 03, which holds a GEO slot's longitude and inclination instead.

Try changing:
- Orbit altitude: lower decays much faster (try 350 or 300 km).
- Drag area or coefficient.
- Deadband.

Note:
- Drag uses real space weather; 2030 is NASA MSFC's 50th-percentile prediction.
- Cd 3.0: ESA AD10's operations value. The Budget page's Launch delays repeats the budget for launches \
up to 5 years late.""",

    "19": """\
leo-comms-1 points its solar panel at the Sun, and slews its antenna to the Berlin ground station whenever \
the station is in view, then back. Power and the radio link follow what actually happens.

The run starts at 08:30 UTC, just before Berlin passes under the orbit: a high pass (about 60 deg) \
around 10-18 min in, and a low one (about 15 deg) one orbit later, around 107-112 min in.

What to look at, across each pass:
- berlin-gs.access_to_leo-comms-1.has_access: the passes themselves.
- leo-comms-1.comms_pointing.active_mode: 1 during the pass.
- leo-comms-1.comms_pointing.pointing_error_deg: large at the switch, then settling.
- leo-comms-1.battery_charge: dips while transmitting.
- berlin-gs.access_to_leo-comms-1.link_margin_db: poor during the slew, healthy once pointed, worse at low \
elevation, empty outside passes.

Try changing:
- The station's minimum elevation.
- Antenna beamwidth: narrower makes pointing error matter more.
- Comms power, or the duration (Berlin's next passes come about 13 h later, around 23:00 local time).

Limitations:
- The link budget uses a simplified antenna pattern, not Basilisk's antenna and link-budget modules.""",

    "20": """\
Template 07's hardware with thermal models: a thermal sensor on the Sun-facing +Z panel heats in sunlight \
and cools in eclipse, and reaction wheel rw-1 carries a motor-thermal model.

What to look at:
- sat-1.sensor.therm-1 (temperature) rising in sunlight and falling in each eclipse.
- sat-1.actuator.rw-1.motor_temperature: it rises only ~0.1 C above its 20 C ambient. The motor heats \
from wheel power and friction, and this gentle slew uses little of either.

Try changing:
- therm-1's facing direction, area, absorptivity, emissivity, mass or specific heat (more heat capacity \
responds more slowly).
- rw-1's motor efficiency (closer to 1 means less heat; 1 itself is rejected) -- it only shows on a wheel \
that works hard.

Limitations:
- The thermal sensor's power draw is constant (no on/off duty cycle yet).
- Only two temperatures, no thermal model: templates 33 and 34 show the thermal analysis (nodes, heaters, \
hot and cold cases).""",

    "21": """\
Two copies of one 300 kg Sun-pointing spacecraft, each built from flat plates (facets): its box and a \
2.5 m^2 solar array on a boom 1.5 m off to +Y. Sunlight and drag push on that array off-centre, a small \
steady torque. rods-off has only reaction wheels; rods-on also has torque rods.

What to look at:
- rods-off.rw_speeds: after the first turn to the Sun, the wheels soak up the torque all day -- about \
1.8 N*m*s stored by the end, rw-x near -830 RPM.
- rods-on.rw_speeds: the torque rods hand that momentum to Earth's magnetic field; the wheels stay under \
~20 RPM.
- rods-on.mtb_dipole_commanded: the rods working against the torque.

Try changing:
- The array's centre of pressure (rods-off: surface facets): back to y = 0 and the torque disappears.
- Its area or reflection coefficients: torque scales with both.
- Altitude: lower adds drag torque on the array.

Limitations:
- Facets are fixed to the body: the array does not rotate to track the Sun.""",

    "22": """\
Start here for your own mission: a 150 kg satellite in a 550 km Sun-synchronous orbit with what every \
LEO mission needs -- degree-80 gravity, Sun and Moon, drag (2030 space weather is NASA MSFC's \
prediction) and solar pressure -- and the Berlin ground station. No attitude, so a day runs in seconds.

What to look at:
- The Timeline: four Berlin passes (the first 10-18 min in) and 15 eclipses of about 35 min.
- my-sat.orbit_elements_mean.raan: the orbit plane turns about 1 deg a day, in step with the Sun.
- Explain (Scenario › Overview): everything this scenario switches on, in one view.

Make it your own (Save As first):
- Scenario › my-sat: your mass, drag area and orbit (a TLE works too).
- Ground stations: add yours.
- Scenario › Environment: the duration and solar activity.

Try changing:
- Altitude 400 km and 30 days: drag lowers the mean semi-major axis ~1.8 km (at 550 km only ~0.1 km).
- Scenario › Spacecraft, Choose a satellite..., for one with hardware (see 23).""",

    "23": """\
A complete small-satellite mission to copy and edit: the 150 kg microsatellite preset in Sun-safe \
pointing, with a radio link to Berlin. Its datasheet hardware has six sun sensors, four wheels in a \
pyramid and sensor errors the flight software sees. Its budgets list 16 items in three system modes.

A Mission Sequence stops at the start and end of the first pass (about 10 and 18 min in), reports both, \
then coasts on for an hour.

What to look at:
- Results > Output: the two reports.
- berlin-gs.access_to_smallsat-1.link_margin_db: 11 dB at the 10 deg edge of the pass, 21 dB at its peak.
- smallsat-1.rw_speeds: up to ~350 RPM while turning to the Sun, then the torque rods bring them back \
near zero.
- smallsat-1.sun_heading_body: within about 1.2 deg of the Sun, the sun sensors' error.
- smallsat-1.sensor.css-4.albedo: Earth's reflected light, up to a quarter of full.
- smallsat-1.battery_charge: full in sunlight, about 35 Wh used in the 35 min eclipse.
- Spacecraft model › Mass budget and Power › Power budget: the list's mass and power (example values with \
sources; see 38).
- Thermal › Solve: the battery at 16 to 20 degC, the avionics at -1 to 5 degC (heat pipe to the -x radiator).

Try changing:
- Pointing mode locationPointing at berlin-gs, to aim at the station.
- The transmitter power or data rate (Communications section).
- Add a station-keeping thruster (see template 18).""",

    "24": """\
Template 05's formation, held by Basilisk's mean-element feedback (meanOEFeedback) instead of the \
drift-orbit controller: continuous small burns on all six mean orbital elements. Same spacecraft, orbits \
and thruster, so you can compare the two runs.

What to look at:
- follower-1.phasing_keeping.separation_error: within ~0.0005 deg (65 m) after the first day, against \
kilometres in 05.
- follower-1.phasing_keeping.force: requests of a few mN; applied drops to 0 in each eclipse, when nothing fires.
- follower-1.phasing_keeping.delta_v: about 0.46 m/s in 14 days, against 0.014 m/s for 05's 90 days.

Try changing:
- Control law back to Drift orbit, or Hill-frame PD (needs a closer formation, about 1 km).
- Mean-element gain: higher holds tighter and spends more.
- Target separation: start off target and watch it close the gap within a day.

Note:
- The law needs Earth gravity of degree 2 or more (J2).""",

    "25": """\
A 20-run Monte Carlo batch with the uncertainty a real launch leaves: each run starts on a slightly \
different orbit (1-sigma: 1 km in semi-major axis, 0.02 deg in inclination, 0.1 deg along track) and flies \
with a drag coefficient between 2.2 and 3.0. Three days at 400 km, with real space weather.

What to look at:
- Run it in Monte Carlo mode (the mode beside Run): Results > Monte Carlo opens on the runs' spread.
- The runs start ~10 km apart along track (1-sigma) and spread ~150 km a day: a lower orbit is faster.
- The Runs table: sort by semi-major axis to see the lowest orbits pull ahead.
- Drag alone (spreads set to 0) separates them by only ~10 km in three days.

Try changing:
- Number of runs, for smoother statistics.
- The element spreads, for a better or worse launcher.
- Add a dry-mass dispersion: with drag on, mass matters (compare template 09).""",
    "26": """\
An Earth-observation microsatellite and its data: a camera (80 kbit/s, orbit average) and housekeeping \
write into a 3 Gbit onboard memory, and an S-band patch antenna on the nadir face sends it to Berlin at \
5 Mbit/s whenever the link closes. Two days, pointing at nadir.

Berlin sees the satellite in two groups of passes a day, 9 to 11 h apart. Between them the camera fills \
the memory, and what no longer fits is lost.

What to look at:
- eo-sat.data_handling.stored: filling between passes, emptying in them, full in the long gaps.
- eo-sat.data_handling.data_lost: 0.9 Gbit of the 14.5 Gbit generated; the memory is first full 12 h in.
- berlin-gs.access_to_eo-sat.link_margin_db: 16 dB at the best pass, 3.7 dB at the 10 deg edge, where \
Berlin is 65 deg off the patch's boresight (.antenna_off_boresight).
- eo-sat.battery_charge: never under 252 of 300 Wh: drives turn the wings to the Sun.
- Spacecraft model › Equipment list: 23's list plus camera, memory and drives.
- Thermal › Solve: the camera at 6 to 10 degC, the avionics at -3 to 3 degC (heat pipe to the side radiators), \
the battery at 19 to 23 degC.

Try changing:
- Memory capacity 8 Gbit (Communications section): nothing is lost.
- Add a ground station on Svalbard (78.23 N, 15.39 E): everything generated is downlinked.
- Data rate 10 Mbit/s: the edge margin falls to 0.6 dB.
- Antenna pattern: a gain table from your datasheet.""",
    "27": """\
A 300 kg satellite whose cells sit on two deployed wings, 2.4 x 1.0 m and 8 kg each, one on each side. Each \
wing is a panel on a spring-damper hinge, so it flexes and its motion acts back on the attitude. The \
satellite starts 71 deg off the Sun and turns to it with its wheels. 2.4 hours.

The wings' first mode is assumed: 0.2 Hz with the hub held fixed, and 0.5% damping. Use your array's \
measured or analysed value.

What to look at:
- flex-sat.solar_array.wing-1.deflection: 0.07 deg as the wheels start the turn, ringing at 0.25 Hz. \
Free of the hub's mass, the wing rings faster than its hub-fixed 0.2 Hz.
- The ringing is below 0.001 deg within 4.5 min: the attitude control damps it through the hub.
- flex-sat.sun_heading_body: within 0.1 deg of the Sun after 7.2 min, the same as with the wings rigid.
- flex-sat.solar_array.wing-1.power: up to 980 W per wing in sunlight, 0 in each eclipse (the first from 23 to 58 min).

Try changing:
- First mode 0.05 Hz (Flexible solar arrays, Power section): the wings swing 0.94 deg and ring at \
0.065 Hz, and the pointing still settles as before.
- Damping 5%: the ringing dies only slightly sooner, since the control already damps most of it.
- Recording interval 5 s: Explain warns that the samples are too far apart to show the flexing.

Note:
- Flexible arrays need the rkf45 or rkf78 integrator.""",
    "28": """\
A 300 kg satellite built in the 3D model editor: an octagonal bus, two solar wings, a dish, a star \
tracker and a heavy unit inside, off to one side. Its mass, center of mass, inertia, drag and sunlight \
surfaces and 3D look all come from the model. Sun-safe pointing, wheels only; three orbits.

What to look at:
- Spacecraft model › Parts: the center of mass is 4.0 cm toward +x and 6.5 cm toward -z of B, the bus centre; \
small products of inertia (Ixz 1.4, Iyz -0.8 kg m^2) turn the principal axes by up to 7°.
- octa-sat.rw_speeds: up to 890 RPM in the turn to the Sun, then rw-y drifts about -1.9 RPM an orbit: \
sunlight pushes 4.0 cm off the center of mass, and no torque rods unload the wheels.
- octa-sat.sun_heading_body: within 0.1 deg of the Sun after 7 min.

Try changing:
- The payload electronics' position x to 0 (Open 3D model editor...): the center of mass moves back to B's \
axis, and rw-y ends near +2 RPM instead of -5.7. At x = -0.3 m it drifts up, to +10 RPM.
- The bus Solid instead of Shell: Ixx falls from 138 to 130 kg m^2.
- Import .obj... in the editor, for your own model.

Note:
- Parts do not shade each other, and the panels are fixed to the body.""",
    "29": """\
Two 150 kg satellites at 550 km, Sun-synchronous. follower-1 starts 2 km behind chief-1 and, on day 1, \
moves to a passively safe helix around it: 300 m radial and cross-track motion. Impulsive burns, planned \
with J2 and fired only in sunlight, make the move and hold it. 4 days.

What to look at:
- follower-1.roe_formation.roe: the e and i vectors reach 300 m within 5 hours. a_dlambda first slips to \
4 km behind (a burn's partner falls in eclipse), then a drift closes it by day 2.5.
- follower-1.roe_formation.min_rn_separation: 0 m while behind (the orbits cross), 292 m or more from \
day 1.2: passively safe.
- follower-1.roe_formation.delta_v: 0.56 m/s for the move, then 0.026 m/s to hold it to day 4, within \
13 m along-track.
- Explain: the e/i-vector diagram. Timeline: each burn and drift.

Try changing:
- Control law Continuous (follower-1's ROE formation): on target by day 1.4, within 3 m from day 2, 1.85 m/s in all.
- The helix's phase to 0 deg (a_dex = a_dix = 300 m, a_dey = a_diy = 0): J2 turns the inclination \
vector, and holding costs about three times as much.
- Generate ROE formation... under the spacecraft list, for another follower.

Note:
- Near-circular Earth orbits only. These satellites are identical, so there is no differential drag to \
compensate.""",
    "30": """\
A 300 kg probe in an 18 000 km x 0.2 orbit around Mars. A 40 deg, 512 px camera sees the planet's disk; \
its place and size give a position, and Basilisk's relativeODuKF filter estimates the orbit from those. \
The filter starts 68 km off. 2 days.

What to look at:
- probe-1.optical_navigation.position_error: from 68 km to under 2 km by day 1 (1.6 km median after \
it); up to 12 km just after each night-side stretch, inside the filter's own 3-sigma.
- probe-1.optical_navigation.measurement_error: one image alone is good to 56 km (median); the filter does \
better.
- probe-1.optical_navigation.measurement_state and .phase_angle: night-side images (phase over 90 deg) are \
not used; 62 % are.
- probe-1.optical_navigation.measurement: the disk is 110 to 152 px in radius over the orbit.

Try changing:
- Disk centre and radius noise (probe-1's Optical navigation) to 0: every image gives the true position.
- Largest phase angle to 180 deg: every image is used, the night side too.

Note:
- The images are computed from the true geometry with 0.5 px noise, not rendered: a crescent's centre \
is not offset as a real one would be. Mars is its system barycentre here.""",
    "31": """A 300 kg probe in a 35 km orbit over the poles of asteroid 433 Eros, whose gravity comes from its NEAR \
shape model. A 30 deg, 1024 px camera sees 100 landmarks on the surface; the tool's Kalman filter \
estimates the orbit from their pixels. The filter starts 100 m off (1 sigma). 2 days.

What to look at:
- probe-1.landmark_navigation.position_error: 5.5 m after the first image, 0.35 m median after, \
up to 4.8 m just after the stretches over the night side, inside the filter's own 3-sigma.
- probe-1.landmark_navigation.landmarks_seen: about 18 landmarks per image; none over the night side \
(22 of 289 images).
- probe-1.landmark_navigation.residual_rms: 0.28 px, the rounding to whole pixels.
- probe-1.small_body.distance: the shape's pull moves the probe between 35.0 and 38.0 km from the centre.

Try changing:
- Added pixel noise (probe-1's Landmark navigation) to 1 px: the residuals grow to about 1 px and the \
error to about 5 m (median over the first half day).

Note:
- Needs the Eros files: Reference data, Download..., Small bodies. Basilisk's camera does not check whether \
terrain hides a landmark. About 4 minutes to run.""",
    "32": """\
The 300 kg small-satellite bus as a 3D model with its equipment mounted: arrays, a star tracker, \
a dish, a nozzle. The design checks find the +y array in the tracker's view and in the nozzle's \
plume. One orbit, with the disturbance torques, the arrays' shading and the tracker's blinding recorded.

What to look at:
- Spacecraft model › Design checks: the field of view, the plume, the mass budget and the launcher envelope.
- Attitude › Actuator sizing: the disturbance torques and the momentum.
- Power › Results: the arrays' shading.
- Attitude › Results: the tracker's blinding (Sun 30 deg, Earth limb 20 deg above 100 km of air, Moon 10 deg).
- Results › Sky View: the Sun, the Earth and the Moon in the body frame against the tracker's field of view and \
exclusion cones.

Try changing:
- The star tracker's tilt to 0 deg (looking level): the array leaves its field of view.
- The nozzle's plume half-angle to 10 deg: the plume clears the array.""",
    "33": """\
The 150 kg microsatellite as a 3D model with a thermal model: MLI on the bus, two arrays, a radiator on the \
anti-Sun face, the battery with two heaters and the avionics inside. Thermal › Solve computes four cases: \
nominal, hot, cold, and cold in safe mode.

What to look at:
- The avionics dissipate the power budget's 60 W bus load; a heat pipe takes most of it to the \
radiator.
- Thermal › Solve (about 2 min): the bus, cut into 10 cm elements, averages 5 to 9 degC in the first three \
cases, its elements -2 to 25 degC. The radiator rejects about 40 W.
- The cold safe-mode case: with the avionics down to 15 W the bus falls to about -25 degC and \
heater A runs most of the time (sized at about 6.2 W).
- In that case the avionics leave their -20 degC limit: the Timeline and the Problems panel show it.

Try changing:
- Heater A's power, or its setpoints (Thermal › Model, Heat loads).
- The safe-mode case's avionics power (Cases): at 20 W they stay in range.""",
    "34": """\
Template 33's microsatellite with its two arrays as flexible wings on hinges. Each wing is a node of the \
thermal model whose faces turn with the hinge angle the run records. Thermal › Solve computes nominal, hot and \
cold, and its Studies run a Monte Carlo of the hot case.

What to look at:
- The wings swing by about 0.01 deg in the Sun-safe turn: their sunlight follows the hinge, and \
the hinge barely moves.
- Each wing at about -48 to 89 degC. The bus, cut into 10 cm elements, averages 11 to 15 degC (its \
elements 7 to 23 degC), and the battery stays at 21 to 25 degC.
- Studies, Monte Carlo (20 runs, the radiator, heat pipe and battery isolators dispersed): the \
battery stays under its 30 degC limit in every run.

Try changing:
- The isolators' conductance (Conductors), then run the Monte Carlo again.
- A wing's first mode (Scenario › microsat-2 › Power, Flexible solar arrays): a softer hinge swings further.""",
    "35": """\
A week of operations for the 150 kg imager: twenty targets around the world, stations at 78 N, 52 N and 33 S, a \
daily star-tracker calibration and 40 min of contacts a day. Run › Plan makes the week's plan in about a minute.

What to look at:
- Run › Plan: about 18 of the 23 images wanted, 7 calibrations and 37 contacts, most over Svalbard.
- The memory chart climbs to 2.6 of 3 Gbit by the end: the booked contacts cannot empty it.
- Requests not placed: Rotterdam's second image loses to the passes over Europe; Kilimanjaro \
and the Danube delta have no lit window within 30 deg off nadir.
- Fly and verify flies the plan in the simulation and compares it with the plan.
- Thermal › Solve: 26's thermal model, with the 25 W camera at 15 to 18 degC.

Try changing:
- The daily contact time (operations, spacecraft, max_contact_s_per_day) to 3600 s.
- Lose a Svalbard pass (select a contact, Lose this pass) and see what the replan moves.""",
    "36": """\
Three of template 35's imagers in Sun-synchronous planes 30 deg apart, reaching the pole \
together, sharing a Svalbard and a Berlin station that serve one spacecraft at a time, for two \
days. Any of them may take a target.

What to look at:
- Run › Plan: 33 passes are wanted by two or three spacecraft; each spacecraft gets 11 contacts.
- The station rows of the chart: whose contact each pass holds.
- Requests not placed: passes lost to a busy station, and the European targets that conflict \
with contacts.
- Thermal › Solve: each spacecraft has 26's thermal model; its 25 W camera stays at 14 to 18 degC.

Try changing:
- One spacecraft's contact priority to 1 and the others' to 2: it takes the contested passes.
- The stations' capacity to 2: two spacecraft at a time.""",
    "37": """\
A 30-run Monte Carlo batch with requirements, a batch seed, outcome statistics and sensitivity. \
Template 25's satellite, half a day at 400 km: each run draws its orbit, drag coefficient (2.2 to 3.0) \
and dry mass (150 kg +/- 7.5 kg).

What to look at:
- Run it in Monte Carlo mode (the mode beside Run): about a minute in one process.
- Requirements tab: R-ALT-01 (lowest altitude at least 389 km, 90 % confidence) is met: no run is \
below, and the bound, 0.074, is under the allowed 0.1.
- R-DECAY-01 (at most 19 m of semi-major axis lost) has no allowed probability: 1 of 30 runs loses \
more, an estimate of 0.033 with a bound of 0.12.
- Statistics: each outcome's percentiles and its distribution over the runs.
- Sensitivity: the drag coefficient drives the decay (rank correlation about -0.9); the dry mass, \
5 % 1-sigma, much less (about +0.3, which 30 runs can give by chance).
- Export report... writes all of it, with the batch's provenance, as Markdown or JSON.

Try changing:
- The batch seed: other draws, so other counts.
- Number of runs: with more runs the bound comes closer to the estimate.
- Processes, for a shorter batch on a computer with several CPUs.

Note:
- The batch seed (37) gives the same draws every time, with one process or many.""",
    "38": """\
The budgets of one small imager in a 550 km Sun-synchronous orbit: 12 items, four system modes, the power, \
mass, pointing and propellant budgets. Each number of the budgets is an example, and its source says so.

What to look at:
- Spacecraft model › Equipment list: the items with mass and maturity, their power modes, the system modes, the \
power settings.
- Power › Power budget: each mode's load, margins and source power. The duty cycles add up to 1, so the last \
row is the average: 54.2 W of load, 77.1 W at the source with margins.
- Spacecraft model › Mass budget: 110.3 kg basic and 22.9 kg of AIAA S-120 growth; with 6 kg of propellant, \
139.2 kg against the 150 kg limit.
- Attitude › Pointing budget: three requirements met; the line of sight at 22.1 of 60 arcsec (0.95).
- Orbit › Delta-V and propellant, Compute budget: 83.0 m/s and 5.23 kg for five years, in an 8 kg tank (about a \
minute).

Try changing:
- A mode's duty cycle: when they no longer add up to 1, the average row goes and Problems says why.
- Clear the camera's imaging power (it becomes TBD): Power › Power budget says Unknown values.
- Power settings: the system margin or a bus's efficiency.

Note:
- The 3D model holds every item (Mass in model): the run flies the same 110.3 kg.""",
    "39": """\
Three ways to give an orbit. Three 150 kg satellites, orbit only and without drag: tle-sat from a TLE, \
state-sat from a position and a velocity, elements-sat from classical elements (550 km, Sun-synchronous).

What to look at:
- tle-sat's Orbit page: a synthetic TLE, not a real satellite: 51.64 deg, about 420 km, its epoch the scenario's.
- A TLE holds SGP4 mean elements. The run converts them at the epoch: the mean semi-major axis stays at SGP4's 6795.4 km.
- state-sat: an illustrative state at the perigee of a 500 x 1500 km orbit, its speed from the vis-viva equation.
- At 63.4 deg, state-sat's perigee does not drift; its node moves about 2.7 deg a day.
- Overview names each orbit's type; Results compares the three orbits.

Try changing:
- A real satellite's TLE: paste both lines. An epoch more than 3 days from the scenario's gets a warning.
- An orbit's type: Convert and switch keeps the same orbit in the other form.
- Import CCSDS OPM/OMM... on the Orbit page, or spacemissionstudio ccsds-import file.opm scenario.json --spacecraft state-sat.

Note:
- The run does not use the TLE's drag term (B*): drag, when on, comes from the spacecraft's own settings.""",
    "40": """\
Continuous low thrust against drag. Two 150 kg satellites at 400 km for three days, orbit only: ep-sat fires \
a 1 mN electric thruster along its velocity all the time, twin-sat has none.

What to look at:
- Mean semi-major axis: ep-sat rises about 2.8 km, twin-sat sinks about 0.3 km under drag.
- ep-sat's constant thrust plots: 1.7 m/s of delta-V and 8.8 g of propellant used, thrust x time / (Isp x g0).
- The thruster is the ENPULSION MICRO R3 of the device catalogue: 1 mN, Isp 3000 s, 1.3 kg of indium, about 15 months of firing.
- The VNB frame (velocity, orbit normal, binormal) turns with the orbit, so no attitude model is needed.
- The command line's run prints the delta-V and the propellant used.

Try changing:
- Direction [0, 1, 0], the orbit normal: the same delta-V turns the plane, and the orbit keeps its size.
- Direction [-1, 0, 0]: a slow descent.
- A lower thrust, to find the level that only holds ep-sat's height against drag.""",
    "41": """\
Velocity pointing with navigation errors. A 150 kg microsatellite on wheels keeps its body y axis along \
the velocity and z along the orbit normal. Its datasheet hardware: a star tracker, a gyro, six sun sensors, \
a magnetometer and four wheels in a pyramid.

What to look at:
- It starts tipped; the wheels turn it onto the velocity within about 10 minutes.
- Navigation Error plots: each error random-walks within its bound (attitude 24 arcsec, rate 4.5e-6 rad/s \
per axis).
- The attitude plots show the truth: within about 0.015 deg of the velocity frame, more from the rate error \
than the attitude error.
- The controller damps a rate that is not there: a rate error of w turns it by about 4 x P/K x w.
- mag-1 (the MM200 of the device catalogue) reads the Earth's field, 19 to 50 uT over the orbit.

Try changing:
- Untick Navigation error: the pointing error drops below 0.01 deg.
- Rate step 0.0005 and bound 0.005 deg/s: the pointing error grows to about 0.24 deg.
- Eccentricity 0.05: velocity pointing then leaves the local vertical by the flight-path angle.

Note:
- The errors are the datasheet ones: the ASTRO APS's 8 arcsec and the ARIETIS-NS's 1.5e-6 rad/s, bounded \
at 3 sigma. Seed 41 repeats them.""",
    "42": """\
Drag from a tabular atmosphere. A 150 kg satellite at 350 km reads NRLMSISE-00's nominal profile, a table of \
density by altitude that Basilisk ships: no solar cycle, no day or night. Two days from 1 October 2024.

What to look at:
- Mean semi-major axis: it falls about 0.4 km in two days.
- The run's provenance names the table's file, with its SHA-256.
- Orbit › Lifetime and disposal, Estimate lifetime: it reads the same table, re-entry after about 350 days at \
its default drag coefficient, 2.2.
- The estimate warns that a table has no solar activity: use NRLMSISE-00 for a lifetime.

Try changing:
- Atmosphere model NRLMSISE-00: the real space weather of October 2024, near the solar maximum. \
The orbit falls about seven times as far, and re-entry comes within about two months.
- Exponential: almost no drag. Its 8.5 km scale height from sea level is far too thin at this height.
- Atmosphere table Earth-GRAM 2016: it stops at 200 km, so no drag at 350 km, and the run says so.""",
    "43": """\
A 3D model from shapes no other template uses. A 150 kg microsatellite: a cylinder bus with a sphere tank \
inside, a cylinder boom with a sphere magnetometer at its tip, and a camera imported from an .obj file. The \
run flies the mass, center of mass, inertia and surfaces of the model.

What to look at:
- Spacecraft model › Parts: the bus with its equipment. The camera's two parts come from ../meshes/43_synthetic_camera.obj, a \
synthetic file in millimetres: a closed box (Solid) and an open hood (Shell).
- The model gives 150 kg, the center of mass 2.0 cm toward the boom and 4.1 cm toward the camera, and a \
product of inertia (Ixz -0.57 kg m^2).
- A curved part is drawn with flat sides (Segments); its mass properties are those of the true shape.
- Results > 3D View draws it; the tank is inside the bus.
- Without attitude control, gravity, drag and sunlight turn it slowly: under 0.01 deg/s after 2.4 hours.

Try changing:
- The magnetometer's position, or the boom's length (Open 3D model editor...): the center of mass and the \
inertia follow.
- The camera parts' mass, or their Spread: Solid or Shell.
- Import .obj... in the editor: each group of your own file becomes a part; give its units and up axis.

Note:
- The mesh path is relative to the scenario file. Save As in another folder copies the mesh to \
meshes/43_synthetic_camera.obj there, and the saved scenario names the copy.""",
    "44": """\
Five Monte Carlo dispersions no other template draws, in 12 runs: template 07's 150 kg microsatellite on \
wheels in Sun-safe pointing at 350 km. Each run draws any initial attitude, its body rate, its \
inertia, its SRP coefficient and the atmosphere's density scale. The spreads are illustrative.

What to look at:
- Run it in Monte Carlo mode (the mode beside Run): about half a minute in one process.
- Runs: each run's draws: the attitude as MRP, the rates (nominal plus 0.2 deg/s 1-sigma), the inertia \
(1 kg m^2 1-sigma, turned by 2 deg), the SRP coefficient and the density scale.
- Sensitivity: the density scale alone moves the orbit (rank correlation -1 with the lowest altitude).
- The attitude, rate and inertia do not reach the orbit: with 12 runs, chance gives correlations up to 0.6.
- Run this case on any run: the wheels turn +z to the Sun within 5 minutes, from up to 132 deg away.

Try changing:
- The density scale's bounds (0.7 to 1.3), or a normal draw.
- The body rate's 1-sigma to 2 deg/s: the wheels take longer.
- More runs: the chance correlations become smaller.
- After Save As: Scenario > Assumptions, New..., and set monte_carlo.spread_statistic to sample: the \
Statistics' standard deviations then divide by n - 1.

Note:
- The batch seed (44) gives the same draws every time, with one process or many.""",
    "45": """\
Solar activity at the 95th percentile, over a run longer than one Basilisk simulation can hold. A 150 kg \
satellite at 400 km for 110 days from 1 January 2030, orbit only, with drag from NRLMSISE-00.

What to look at:
- Mean semi-major axis: it falls about 9.2 km in the 110 days.
- Scenario › Environment, Solar activity: Conservative, MSFC's 95th percentile (ESA AD10's case for operations).
- In early 2030 that is F10.7 about 78 and Ap about 15, from NASA MSFC's prediction of December 2026, \
which the app ships.
- Basilisk's clock holds about 104 days. The run is two simulations, 90 days and then 20, chained into one: \
the plots go on past day 90 and day 104 without a step.
- The Log names the space-weather files the run used.

Try changing:
- Solar activity Low (5th percentile): the orbit falls about 6.0 km; Nominal (50th), about 7.4 km.
- Source local_file and Local file: your own CelesTrak space-weather file (.txt or .csv).
- Duration 400 days: five segments; set Record every to keep the results small.

Note:
- J2 gravity only and a 60 s step, the longest without a warning, keep the run short (under a minute).
- Orbit › Lifetime and disposal estimates the whole lifetime, by default at the 50th percentile (AD10 for end \
of life).""",
    "46": """\
Mission Sequence control: assignments, a while loop, an if and a script block raise a 150 kg satellite from \
400 to 420 km with a 20 mN electric thruster (illustrative values). Two-body gravity and no drag: only the \
thrust changes the orbit.

What to look at:
- Mission sequence: "Thruster off" (an assignment sets the thrust to 0), a coast, then "Thruster on".
- "Fire until 420 km": a while loop that propagates 0.05 day at a time while the altitude is below 420 km.
- The loop runs 21 times, so the thruster stops at day 1.3. "Thruster off again" sets it to 0.
- "Check the altitude": an if that takes the "Raised" snapshot only when the altitude is 420 km or more.
- The script block adds a row to Results > Output: the semi-major axis (6798.7 km) and the period \
(93.0 min), from the position and velocity.
- 11.7 m/s of delta-V and 123 g of propellant for the 20 km.
- Before it runs the script block, the run asks you. Read its code first (Mission sequence > Semi-major \
axis and period). On the command line, run needs --allow-scripts.

Try changing:
- The while condition's 420000.0 to 450000.0: the loop runs about 30 more times.
- The value of "Thruster on" to 0.01: half the thrust, and the loop runs about twice as often.
- Disable the script block: the run then does not ask.

Note:
- In a condition, altitude_m is the distance from Earth's center less the equatorial radius.""",
    "47": """\
Sensor faults on two microsatellites side by side in Sun-safe pointing, with the same sensors. On \
faulty-sat three have a fault: css-2 is stuck at its largest output, the magnetometer's z axis spikes, and \
the thermal sensor's reading is stuck at 20 C. healthy-sat shows the true readings.

What to look at:
- css-2 faces away from the Sun: healthy-sat's reads 0, faulty-sat's reads 1.0 all the time.
- mag-1, z: faulty-sat's reading is now and then three times the field, in about 1 % of the samples; x and y \
match healthy-sat's.
- therm-1: healthy-sat's warms from 0 to about 53 C in sunlight and cools in Earth's shadow (from minute \
25); faulty-sat's stays at 20 C.
- Both fly the same attitude: their flight software reads the true state, not these sensors.

Try changing:
- css-2's fault mode: random (noise instead of the reading).
- The magnetometer's spike probability, spike amount or fault axis.
- The thermal sensor's measurement fault mode: spiking.

Note:
- A fault also reaches the flight software where it reads these sensors: the Sun heading estimated from \
sun sensors, and the magnetometer of the torque rods' momentum management.
- Here the flight software reads the true state, so the faults change the readings only.""",
    "48": """\
A 150 kg Earth-observation microsatellite with a detailed thermal model: 39 nodes built from its 3D \
model. It has two heat pipes, radiation inside the bus, battery heaters, \
and five cases from cold safe mode to hot end of life.

What to look at:
- Thermal › Model: every unit, panel, mirror and the tank is a node; conductors come from contact coefficients \
and NIST aluminium data.
- Thermal › Solve (about 7 min; untick Size the heaters for about 3 min): the bus at 5 to 7 degC in standby, 20 \
degC hot at begin of life and 28 degC at end of life.
- eo-thermal.solar_array.wing.sun_angle: a drive keeps the wing 17 deg off the Sun.
- Hot end of life: aged radiator paint and MLI lift every unit by about 8 K; the focal plane reaches 32.5 of \
its 35 degC.
- Cold safe mode: the bus falls to -6 degC; the mirror, focal plane, tank and thruster leave their ranges, and the \
battery heaters run all the time (sized at about 5.5 W).
- Thermal › Studies: a Monte Carlo of hot end of life (20 runs) keeps every node in range; the focal plane \
reaches about 34 degC.

Try changing:
- The battery heaters' power (Heat loads): 5 W now, the sizing asks for about 5.5 W.
- The tank heater's power (Heat loads) in cold safe mode: 2 W keeps the tank at 4.6 degC, under its 5 degC.
- The radiators' size in the 3D model, then run again and Solve the hot end-of-life case.""",
    "49": """\
Four links between two terminals each: a 550 km imager sends its data through a relay in geostationary \
orbit (10 deg E) to Berlin, talks to a twin 480 km behind it on an S-band crosslink, and Berlin commands \
it directly. One day, orbit only.

Each link gives range, range rate, light time, Doppler shift and rate, whether the two ends see each \
other, the margin, whether it closes, and the data it carries. The ray to the relay must clear 100 km of \
atmosphere and the Moon.

What to look at:
- link.leo-to-relay.in_view: the Earth hides the relay for about 40 min of every orbit.
- link.leo-to-relay.doppler: up to +-660 kHz at 26 GHz, crossing zero once per contact.
- link.leo-to-relay.margin: 4.7 to 6.7 dB; 2.9 Tbit carried in the day.
- link.relay-to-ground: a fixed range of 38,610 km, no Doppler and a 20 dB margin all day.
- link.uplink: four passes, 27 min in all; the Doppler is +-48 kHz at 2.05 GHz.

Try changing:
- Grazing altitude 0 km on leo-to-relay: the relay is in view 70% of the day instead of 67%.
- Light time off on leo-to-relay: the range moves by up to 1.06 km and the Doppler by 100 Hz.
- Data rate 4 Mbit/s on the formation link: the margin falls 6 dB, to about 0 dB.""",
    "50": """\
A 500 kg observatory on a halo orbit around the Sun-Earth L2 point, 1.5 million km beyond the Earth, \
flown with the real Sun, Earth and Moon. It starts on the periodic orbit of the three-body problem and \
has no station keeping.

What to look at:
- Results > Plots > Orbit > Position from the Libration Point (Rotating Frame): x points away from the \
Sun, z out of the ecliptic; the halo rises up to 300,000 km above it.
- Distance from the Libration Point: from 340,000 to 730,000 km over the first 90 days.
- After about 90 days the distance keeps growing: the orbit is unstable, and without corrections the \
observatory drifts away (970,000 km at day 120).
- Results > Overview: a note gives the periodic orbit's period, 180.1 days.

Try changing:
- Duration 150 days: a warning says that the observatory left the orbit at about day 130.
- Point L1: the same halo on the Sun side of the Earth (period 177.7 days), as unstable.
- Family Planar Lyapunov: an orbit in the ecliptic, 300,000 km along x from L2.
- Amplitude, up to 1.35 million km: the period falls from 180 days at small heights to 173 days.""",
    "51": """\
A 300 kg satellite held in the orbit frame, its two wings along the orbit normal, each on a solar array drive. \
wing-1 turns about one axis on a slip ring and draws 5 W. wing-2 turns about two axes, between end stops at \
+-170 deg. 2.4 hours.

What to look at:
- track-sat.solar_array.wing-1.sun_angle: 17 deg once turned, the Sun's angle to the orbit plane, which one axis \
cannot take out.
- wing-2.sun_angle: 0 deg. Its second axis tips the wing by up to 18 deg (wing-2.drive_elevation).
- wing-2.drive_angle: at 38 min, in eclipse, it reaches its +170 deg stop, then turns back the long way.
- wing-2 faces the Sun again at 51 min, before the eclipse ends at 58 min. At 2.3 hours it reaches the stop \
again, in sunlight.
- Over the run, wing-2 makes 1365 Wh and wing-1 1306 Wh. Both wings flex by at most about 0.4 deg.
- Results › 3D View: both wings turn on their drives. wing-1 hangs on one drive with a slip ring, wing-2 on two \
small ones, which turn its boom and tip the wing.

Try changing:
- wing-2's end stops to -180 and 180 deg: it still turns back once an orbit, as the stops never let it cross.
- wing-2's elevation limit to 10 deg: it then stays 7 deg off the Sun.""",
    "52": """\
A 150 kg microsatellite leaves its launcher tumbling at 5.4 deg/s. Its three 15 A*m^2 torque rods take the \
rate out with the B-dot law while its three wheels rest. When the rate stays below 0.5 deg/s for 2 minutes, the \
wheels take over and hold it in the orbit frame. 2.5 hours.

What to look at:
- sat-1.detumble.body_rate: from 5.4 deg/s down to 0.5 deg/s in about 121 min, one and a quarter orbits.
- sat-1.detumble.active: 1 while the rods detumble, then 0.
- sat-1.mtb_dipole_commanded: the rods at their 15 A*m^2 limit at first, then less as the rate falls.
- sat-1.rw_speeds: the wheels get no torque while the rods detumble. Then they hold the spacecraft within \
0.02 deg of the orbit frame after 10 minutes.
- Results › 3D View: drives turn the two solar wings toward the Sun, also while the satellite tumbles.

Try changing:
- Detumble › Gain: a larger gain is not always faster, as the rods are at their limit at first.
- Detumble › End below rate: a lower limit takes longer, and the wheels start with less to take out.
- The torque rods' largest dipole: smaller rods take longer to detumble. At half \
of it, the detumble does not end within the run.""",
    "53": """\
A 330 kg platform catches a 150 kg satellite with a robotic arm, takes it closer, brings it back and lets it go. \
A telescopic boom takes a camera out first. 36 minutes, all in sunlight. The arm and the boom are this example's own.

What to look at:
- Results › 3D View, Follow servicer: the boom slides out by 1.6 m until 2 min, the arm unfolds, and client comes up \
from below. Zoom in.
- docking.capture.gap: client starts 11 m from the gripper and closes in at 0.02 m/s. The gripper catches it at 13.8 min.
- docking.capture.approach_propellant: the approach takes 16 g.
- servicer.hinged.gripper.joint_force: 0.62 N at the catch, up to 0.06 N in the moves.
- servicer.hinged.upper arm.angle: moves to 75 deg by 20 min, back to 50 deg by 27 min. The arm lets go at 29 min.
- servicer.attitude_sigma_BN: the moves of the arm turn the platform by up to 3.5 deg, and its wheels bring it back.
- The warning on the weak motors: with client on the arm, the joints swing at 0.017 Hz, not 0.11 Hz. So the arm \
moves slowly.

Try changing:
- Scenario › Docking, closing speed to 0.05 m/s: the load at the catch goes up to 1.5 N.
- The drive frequency of the three hinges to 0.05 Hz: the forearm then follows up to 1.7 deg late, and client swings \
by up to 17 deg, not 4 deg.""",
    "54": """\
A 330 kg carrier lets a 150 kg microsatellite go with a push of 0.05 m/s. Five minutes later the two folded wings of the microsatellite open on spring hinges, latch and charge its battery. 30 minutes, all in sunlight. A contact study shows a touch at the port.

What to look at:
- Results › 3D View, Follow sat-1: sat-1 leaves at 2 min, and its wings unfold at 7 min. Zoom in.
- docking.separation.gap: 16 m when the wings start to open, 130 m at the end.
- sat-1.hinged.wing +z root.angle: 90 deg to 0. The root hinges latch at 8.9 min, the outer hinges at 9.2 min.
- sat-1.hinged.wing +z root.power: the cells make no power while they are folded. The four panels give up to 543 W.
- sat-1.battery_charge: it falls to 134.5 W*h, and the battery is full 2 min after the wings start to open.
- Scenario › Contact, touch, Run study: the rings touch twice at 0.03 m/s, with up to 78 N, and part again.

Try changing:
- Mass and drag › Arms and booms: clear the moves of both wing -z hinges. This wing stays folded: half the power, and \
the satellite turns by 1.2 deg while the other wing opens, not 0.04 deg.
- The drive frequency of the four hinges to 0.04 Hz: the wings open in half the time, with four times the torque.""",
    "56": """\
A satellite points its camera at the ground until its battery is at 50 %. Then its flight software turns the \
solar cells to the Sun, and goes back at 52 %. 15 minutes, in sunlight. Made for a run with NASA cFS, which takes \
as long as its simulated time. It also runs without cFS.

What to look at:
- sat-1.pointing_modes.mode: 0 for nadir, 1 for charge. It changes at 78 s, 463 s and 687 s.
- sat-1.battery_charge: 74.2 to 78.4 W*h of 150 W*h.
- sat-1.rw_speeds: up to 562 RPM in the turns between the two directions.
- sat-1.data_handling.data_downlinked: Tokyo receives 0.81 Gbit from 417 s to 806 s.
- The command "cfs describe" with this scenario: its messages and commands on the Software Bus of cFS.

Try changing:
- Software › Modules and modes, Changes of mode: the second value to 0.55 gives only one change back, at 837 s.
- Power › Panel area 0.4 m^2: four mode changes, the first change back at 302 s.
- Data handling › remove the camera: the battery reaches 50 % at 160 s, not 78 s.""",
    "55": """\
What the payloads of a satellite give, from the design and along the run. The satellite is that of template 26. Its \
instruments have values of this example's own. 3.4 hours, pointing at nadir. The run does not count with them.

What to look at in Scenario › Payloads:
- camera: 1.5 m panchromatic and 6.2 m colour pixels in a strip 12 km wide.
- radar: 2.4 x 3.3 m by day and night, in a strip 30 km wide.
- infrared: temperature differences of 0.05 to 0.07 K in a strip 73 km wide.
- ships (AIS): 29 % of the messages are read. After Run: 54 % of the North Sea are noticed.
- profiler: 1189 weather profiles a day with GPS and Galileo. After Run: a map of 168.
- altimeter: the height of the sea to 4.1 cm. Its tracks are 265 km apart, and repeat after 151 orbits.
- watcher: targets to 10.2 mag. After Run: it detects 3 pieces of debris.
- broadband: 38 Gbit/s from 37 beams. After Run: Athens has a link for 40 s.

Try changing:
- camera, angle off nadir 30 deg: panchromatic pixels of 1.8 x 2.1 m.
- radar, Spotlight: 1.1 m along the flight, but only 32 % of the strip is in an image.
- infrared, detector temperature 90 K: the cooler needs a third less.
- ships, messages at the same time 2: 96 % are noticed.
- profiler, GLONASS too: 1847 profiles a day.
- altimeter, turns of the repeat 91: tracks 29 km apart.
- watcher, aperture 40 mm: no fragment.
- broadband, 1 colour: 18 Gbit/s.""",
}
