# Changes to computed results

Every change that moves a number SpaceMissionStudio computes is recorded
here, with the value before and after, so that a result from an earlier
version can be explained. It is the record the transparency plan asks for
(`docs/transparency_audit.md`, Section 9.1): a number changes only to fix a
defect or by a decision, never as a side effect of a refactor.

The regression baseline (`tests/test_golden_outputs.py`) fails on any
change. A change is entered here first; then the baseline is rewritten
(`docs/developer/README.md`, "The regression baseline").

Each entry gives: the date and pull request; what changed and why (the
defect, with its number in the audit, or the decision); the outputs
affected; their values before and after, for at least one template or
case; and how it was checked.

Newest first.

## 2027-01-02: the command of the magnetic torque rods is right in every step (decision ROD-1)

**Nine of the 58 templates change, all but one by less than a plot shows
(23, 26, 27, 33 to 36, 48 and 51).** Each template was flown over its
whole time, before and after.

| Template | Steps with a wrong command, before | Largest change of a rod command | Largest change of a wheel speed |
|---|---|---|---|
| 23, complete small satellite | 2 | 20.7 A·m² in one step (the rods have 15 A·m²) | 0.040 rad/s of 37 rad/s, 0.00004 rad/s at the end |
| 48, detailed thermal model | 1 | 0.22 A·m² | 0.0004 rad/s |
| 51, Sun-tracking arrays | 2 | 0.13 A·m² | 0.00007 rad/s |
| 26, data and its downlink | 22 | 0.068 A·m² | 0.0001 rad/s |
| 35, a week of operations | 40 | 0.028 A·m² | 0.0002 rad/s |
| 34, flexible arrays and thermal | 6 | 0.006 A·m² | 0.00001 rad/s |
| 27, flexible arrays | 2 | 0.0055 A·m² | 0.000004 rad/s |
| 36, three imagers | 29 | 0.0007 A·m² | 0.001 rad/s |
| 33, thermal model | 2 | 0.00005 A·m² | 0.00007 rad/s |

- After the change, no step has a wrong command.
- A plot has fewer points than the run has steps. The table shows the
  change at these points. It can be small where the wrong step is between
  two of them.
- The steps with a wrong command are other ones with other data files. The
  regression baseline has no measured Earth orientation. There, a wrong
  step 130 s after the start of templates 35 and 36 moved a wheel speed by
  0.007 rad/s.
- **Template 23** is the only one whose attitude moves: by at most 0.005°,
  after the wrong command 75 s after the start.
- **Regression baselines recorded again:** 23 (38 numbers, by at most 7.5e-5
  of their scale), and 35 and 36 (13 numbers each, by at most 6.6e-5).
  The other ten templates with the module keep theirs.
- **The same in all templates:** orbits, passes, events, battery charge and
  the thermal results. Templates 13, 21, 52, 55 and 58 have rods too, and
  none of their results changes.
- **Why:** in about one step of 10,000 to 30,000, the solver in Basilisk's
  module (`svdcmp`) stops after 30 iterations without a result. The
  command of that step is wrong. The last bits of the field decide which
  step it is, so it was another one on another computer.
- **Checked with:** the exact answer for three rods along the body axes in
  the fields where the solver stops (`tests/test_rod_momentum.py`). Also
  numpy's pseudo-inverse for 1 to 6 rods in any direction, and Basilisk's
  module in the fields where its solver ends. With a start changed by 5e-14
  of itself, the rod command of template 51 moved by 0.71 of its scale
  before and by 1e-11 now.

## 2027-01-01: six faults that the comparison with other programs found (EV-2, EV-3, EV-4, EV-7, EV-8, EV-10)

**Of the 57 templates, one run changes (30), two lists of windows (35, 36) and
five re-entry estimates (32, 33, 34, 38, 48).** The comparison is on
[Validation against other programs](validation.md).

| What changes | Before | Now | Checked with |
|---|---|---|---|
| EV-3: an orbit around Jupiter | The GM of Jupiter with its moons, 126712767.881 km³/s². In an orbit 3500 km high, 1480 km from the right place after a day | The planet's own GM, 126686531.900 km³/s² | Orekit, 4.5 m after a day |
| EV-4: an orbit around Mercury, Mars or Venus | Rounded GM values: 4.6, 0.8 and 0.03 km from the right place after a day | The values of JPL's DE440 | GMAT (Mars, Venus) and Orekit (Mercury) |
| EV-2: a Lambert transfer with whole turns on the way | The first of its two solutions, for example a burn of 3.78 km/s | The solution with the smaller burn, 1.05 km/s in that case | Tudat |
| EV-10: the table of the US Standard Atmosphere 1976 | Its altitudes, which are geopotential, were taken as heights. The air was too thin by 1 % at 20 km, 4.8 % at 50 km and 15 % at 80 km, and the heat of a re-entry up to 6 % too high | The altitudes are turned into heights | Tudat, density within 0.1 % and heat within 0.002 % |
| EV-7: the Sun for the eclipses of an imported orbit, and for a thermal case at a beta angle | In the equator of the date, 0.37° from J2000 in 2026 | In J2000 | ERFA and Orekit |
| EV-8: the windows of targets in the planner | The edge of a window was up to about half a step too early or too late, and the window always too short | Each limit gives its own edge, and the nearest one counts | Orekit, within 0.2 s at a step of 10 s |

In the templates:

| Template | Before | Now |
|---|---|---|
| 30, position after 2 days | | at most 0.19 km from before |
| 30, error of the estimated position at the end | 1667 m | 1659 m |
| 35, mean length of the 46 windows | 69.7 s | 70.3 s. Four windows change, by up to 9.5 s. The plan is the same |
| 36, mean length of the 20 windows | 65.0 s | 65.3 s. Four windows change, by up to 2.0 s. The plan is the same |
| 32, 33, 34, 38, 48, height at which parts burn up | | at most 0.21 km from before. The casualty area is the same |

- **Why:** each is a fault, which a program of others showed. A planet that
  pulls from far away keeps the GM with its moons, which is right there.

## 2027-01-01: an orbit-only run does not use the centre of mass (decision E2E-D9)

**No template changes.** Only an orbit-only scenario whose spacecraft has
its centre of mass beside the body's origin gives other numbers.

| What changes | Before | Now |
|---|---|---|
| Template 50 with station keeping, 150 days, the centre of mass 0.24 m off | The run stopped after 12 days | The same orbit as with the centre of mass at the origin |
| Template 03 with the same offset | 10.8 m from the orbit with the centre of mass at the origin | 0 m |
| Template 01 with the same offset | 0.24 m: the position was that of the body's origin | 0 m: the position is that of the centre of mass |

- **Why:** the run has no attitude. The drag, the sunlight and the burns
  act at the body's origin, so the offset turned the spacecraft faster and
  faster.
- **Checked:** `tests/test_center_of_mass.py` compares whole runs, bit by
  bit.

## 2027-01-01: Basilisk 2.13.0 turns the planet and finds the geodetic altitude itself (decisions B213-12 to B213-14)

**Every example changes, nearly all by far less than its own accuracy.**
Two corrections of the app for faults of Basilisk 2.12 are gone, because
Basilisk 2.13.0 has both right. No file format changes.

| What changes | How much | Why | Templates |
|---|---|---|---|
| Position, in the first 6 hours | at most 0.16 m (04), 0.10 m (39), 0.05 m (22, 38, 49), 0.04 m (42), 0.03 m (05, 18, 24, 25, 29, 37, 40), 0.02 m (45). Less than 1 cm in all others | Basilisk turns the planet at each stage of a step. The app gave it the orientation for the middle of the step | All |
| Position, over a whole run | 7 mm after 3 days (02), 2.1 m after 14 days (18), 12 m after 110 days (45), 2.5 km of 967,600 km after 120 days (50) | The same. The small difference of each step adds up | 02, 18, 45, 50 |
| Cases of a Monte Carlo batch | Some dispersed values are other random numbers for the same seed, with the same statistics. Template 09 draws a dry mass of 463.8 kg instead of 452.7 kg for its first case. In template 37, 2 of 30 cases lose more than 19 m of semi-major axis, instead of 1. In template 44 the spread of two cases is 1.03 m instead of 0.78 m | Basilisk draws the seeds of all modules first, and then some dispersions from the same stream. A run now has fewer modules, so later draws move | 09, 25, 37, 44 |
| Wheel speeds, torques, pointing | at most 0.0064 rad/s in a wheel speed (35, 36); pointing by less than 0.0001° | Follows from the orbit | With attitude control |
| Estimated position error of a navigation filter | 0.5 mm (31) | The same | 30, 31 |
| An angle of the orbit at a full turn | 0° instead of 360°, which is the same direction | Rounding | 16 |
| Eccentricity of a circular orbit, acceleration in free fall | values near 0, other rounding (1e-12 and 1e-13 m/s²) | Rounding | 01, 09, 10, 13, 20, 41 |

**Long time steps are more exact.** The app's correction was exact for the
middle of a step only. The table gives the distance from Kepler's solution
after one day in an orbit of 7000 km radius, with the default integrator rkf78.

| Time step | Before | Now |
|---|---|---|
| 10 s | less than 1 mm | less than 1 mm |
| 60 s | 0.02 m | 0.006 m |
| 300 s | 11 m | 4.8 m |
| 1800 s | 8.6 km | 7.5 m |

- In a 700 km orbit with drag, Sun and Moon, 30 days with dp87 at 900 s are
  304 m from a run at 10 s. They were 14.5 km from it.
- The atmosphere (F-07) changes very little. Basilisk's models get the radii
  of WGS-84, and find the same altitude that the app calculated. They take
  the planet's orientation at the start of a step, not at its middle. That
  is 0.02° of longitude at a 10 s step.
- **An override** of a module `midStepOrientation_<body>` or
  `geodeticProxy_<spacecraft>` has to be taken out of a scenario. These two
  modules are gone. The seeds of a run no longer list them.
- **An exported script** of an earlier version belongs to the app of that
  version, which it names at its top. Export it again for this version.
- Validation against GMAT, the IERS data and SOFA passes with the same
  limits (V-01, V-02, V-04 to V-06). The day with the 20 x 20 gravity field
  is 0.136 m from GMAT (0.126 m before), or 0.162 m at the same UTC
  (0.176 m before). The day with drag is 780 m from GMAT, as before.
- The golden files of all templates are written again. The texts of templates
  37 and 44 give the numbers of their new cases.
- Source of both corrections: Basilisk 2.13.0 (AVS Laboratory, University of
  Colorado Boulder, and the Basilisk contributors; ISC licence).

## 2026-12-31: the pointing error of target pointing, and the firmware loops in C++ (decisions VAL-11 and CFS-80)

**No result of a run changes.** Template 15 gets one new series.

- **New:** a run with Target pointing records
  `<name>.target_pointing.pointing_error_deg` (#677). It is the true angle
  between the pointing axis and the direction to the target. The pointing
  budget does not use it.
- **A closed loop with device firmware:** its pointing error can differ in
  the last digit (#676). The C++ part adds three squares in another order
  than NumPy. The tests allow 1e-9 of the value. Every other
  number of the firmware tests is the same, bit for bit on Linux.
- **The round trip in the report of a firmware test** is smaller, because it
  has less of the app's own time in it: a median of 0.02 ms, before
  0.18 ms. It is a measured time, not a result of the simulation.
- **Affected:** template 15, which only gets the new series. The live 3D view
  in C++ (#674) changes nothing.
- Checked with the golden files, of which only that of template 15 gets the
  new series, with `tests/test_target_pointing.py`, and with
  `cpp/tests/test_native_firmware.py`.

## 2026-12-30: the remaining modules of a step in C++ (decisions STEP-11 to STEP-14)

**Two examples change, in the twelfth digit of a number.** 53 of the 55
examples stay the same over 0.2 days, bit for bit, on a processor with
AVX-512.

| Template | Output | Largest change in 0.2 days |
|---|---|---|
| 31 | `landmark_navigation.position_error` | 2.2e-11 m |
| 31 | `landmark_navigation.velocity_error` | 1.0e-14 m/s |
| 56 | `pointing_modes.pointing_error_deg` | 1.4e-14 degrees |

- **Over their whole length**, eleven longer examples ran in C++ and in
  Python. These are 02, 20, 21, 26, 30, 31, 35, 36, 38, 42 and 49.
  Template 31 differs by up to 1.4e-9 m in the position error after two days.
  Templates 26, 35 and 36 differ in the last digit of the outputs that the entry
  of STEP-1 to STEP-7 names.
- **On a processor without AVX-512**, templates 30, 31, 51 and 52 change by
  rounding too. The largest is the argument of perigee of template 52, by
  2.3e-4 rad: the orbit is nearly a circle, so this angle is very sensitive.
- Checked with `cpp/tests/test_native_modules.py`, which compares each module
  with its Python version, and with runs of each template, before and after.
  The golden files do not change.

## 2026-12-30: the orbit controllers in C++ (decisions STEP-8 to STEP-10)

**The formation examples and the geostationary one change by rounding.** The
controllers of station keeping, formations, thrust and finite burns are in
C++ now. NumPy rounds an arc tangent in another way than the C library.

| Template | Largest change in 40 days, or its whole length |
|---|---|
| 03 | 8.1e-8 rad (true anomaly and argument of perigee) |
| 05 | 2.8e-15 degrees (`phasing_keeping.separation_error`) |
| 24 | 2.1e-15 degrees (the same) |
| 29 | 3.3e-6 m (`roe_formation.roe`), 7.7e-8 m/day (`drag_da_rate`) |

- **Not affected:** each other template, bit for bit.
- **A formation of your own with the continuous control law** can change more.
  Basilisk's law answers the last digit with a jump of millimetres. One run of
  three days had a new target after the first. The old and the new controller
  differed by up to 99 m on the way to it, and by 0.15 m at the end. The old
  controller alone differed by up to 110 m between two processors.
- **The impulsive control law** changes by less than 0.1 micrometres in three
  days without the estimate of drag.
- Checked with `cpp/tests/test_native_orbit_control.py` and with runs of each
  template, before and after. The golden files do not change.

## 2026-12-30: the modules of each step in C++ (decisions STEP-1 to STEP-7)

**On a processor with AVX-512, only the last digit of three outputs changes.**
On another processor, 13 templates change by rounding. NumPy multiplies there in another order, and
the C++ code has one order for every processor. The changes are as large as
the difference between two computers was before.

- **Affected without AVX-512:** templates 21, 23, 26, 27, 32, 33, 34, 35, 36,
  48, 53, 54 and 55. They have magnetic rods, flexible arrays, an arm or drag
  on the attitude, where a rounding error grows. The other 41 of the 54
  templates that were run stay the same, bit for bit.
- **The largest changes in 0.2 days**, as a part of the largest value of the
  same output:

| Template | Output | Change |
|---|---|---|
| 48 | `eo-thermal.sensor.imu-1.accel` | 1.1e-3 (4.5e-10 m/s^2) |
| 48 | `eo-thermal.solar_array.wing.deflection_rate` | 7.9e-4 |
| 36 | `eo-c.mtb_dipole_commanded` | 6.6e-4 (0.010 A m^2) |
| 34 | `microsat-2.mtb_dipole_commanded` | 2.6e-4 (0.0038 A m^2) |
| 26, 33, 35, 55 | the accelerometer | up to 3.9e-5 |
| 53 | `servicer.sliding.boom stage 1.joint_torque` | 4.5e-6 (6.1e-9 N m) |
| 21, 23, 27, 32, 54 | any | below 1e-10 |

- **On every processor:** `comms_pointing.pointing_error_deg` (template 19),
  `antenna_off_boresight` and `link_margin_db` (templates 26, 35, 36 and 48)
  can change in their last digit, by at most 4e-15 dB and 2e-14 degrees.
  NumPy and the C library round a logarithm and an arc cosine in another way.
- An install from source without the C++ modules gives the numbers of before.
- Checked with two runs of each template, before and after, on both kinds of
  OpenBLAS routines (`OPENBLAS_CORETYPE`), and with
  `cpp/tests/test_native_step_modules.py`. The golden files do not change.

## 2026-12-30: schema version 49, a control law in C (decision CTL-9)

**No existing number changes.** The scenario file moves to version 49 for
firmware projects with the interface `control_law`.

- **Affected:** no result. Each template's saved text changes in its
  `schema_version` line only, so its hash changes.
- Checked with `tests/test_own_law.py`, `tests/test_scenario_hashes.py` and
  the golden files, which do not change.

## 2026-12-30: schema version 48, a controller of your own (decision CTL-7)

**No existing number changes.** The scenario file moves to version 48 for
the optional module `designedController` in a spacecraft's flight
software, with its table `design`.

- **Affected:** no result. Each template's saved text changes in its
  `schema_version` line only, so its hash changes.
- Checked with `tests/test_designed_controller.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-29: schema version 47, a spacecraft on the bus of NASA cFS (decision CFS-19)

**No existing number changes.** The scenario file moves to version 47. A
spacecraft can have a block `cfs`. It says how often each message goes to
cFS, its message ID, and the time settings of that cFS.

- New template 56: a satellite whose flight software changes the pointing
  mode with the battery, for a run with cFS.
- **Affected:** no result. Each template's saved text changes in its
  `schema_version` line only, so its hash changes.
- Checked with `tests/test_schema_cfs.py`, `tests/test_scenario_hashes.py`
  and the golden files, of which only the new one changes.

## 2026-12-29: schema version 46, the ground link of a spacecraft (decision GL-18)

**No existing number changes.** The scenario file moves to version 46 for
the optional `ground_link` of a spacecraft: which telemetry packets go to a
ground tool and how often, and the arguments of its flight software
program's commands.

- **Affected:** no result. Each template's saved text changes in its
  `schema_version` line only, so its hash changes.
- Checked with `tests/test_schema_ground_link.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-29: schema version 45, payloads (decisions PAY-1 to PAY-6)

**No existing number changes.** The scenario file moves to version 45 for
the optional section `payloads`. A payload is beside the run: also a
scenario that has one gives the same run as before.

- New template 55: the satellite of template 26 with a camera payload.
- **Affected:** no run. The saved text of each template changes in its
  `schema_version` line only, so its hash changes.
- Checked with `tests/test_payloads.py`, `tests/gui/test_payload_editor.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: templates 53 and 54, and the approach error after a capture (decisions MB-40 and MB-41)

**No number of an existing template changes.**

- New template 53: the robotic arm of a 330 kg platform catches a 150 kg
  satellite, moves it and lets it go. New template 54: a 150 kg
  microsatellite leaves its carrier, and its two folded wings open and
  charge its battery.
- `docking.<name>.approach_error` is 0 from the capture on. Before, it went
  on as the distance from the port, and grew
  after a release. In template 53 it would have been 1.06 m at the end. This
  affects scenarios with a guided approach (schema version 43).
- Checked with the claim tests of both templates in
  `tests/test_template_claims.py` and with their golden files.

## 2026-12-28: arms and booms move in the 3D View (decisions MB-37 to MB-39)

**No existing number changes.** The change is in the drawing only: Results
› 3D View reads the recorded joints of a run.

- Checked with `tests/test_scene_segments.py`, `tests/test_live_view.py`,
  `cpp/tests/test_native_view3d.py` and the golden files, which do not
  change.

## 2026-12-28: the loads in the joints of arms and booms (decisions MB-34 to MB-36)

**No existing number changes.** Each joint of an arm or a boom has two new
series, `joint_force` and `joint_torque`. A scenario without segments has
the same results and the same simulation as before.

- Checked with `tests/test_joint_loads.py`, `tests/test_arms.py` and the
  golden files, which do not change.

## 2026-12-28: schema version 44, a port on an arm (decisions MB-30 to MB-33)

**No existing number changes.** The scenario file moves to version 44 for
the optional `port_1_segment` of a docking. A docking without it builds the
same simulation as before.

- **Affected:** only scenarios with a port on an arm or a boom. Each
  template's saved text changes in its `schema_version` line only, so its
  hash changes.
- Checked with `tests/test_arm_docking.py`, `tests/test_docking.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: schema version 43, guided approach to a port (decisions MB-25 to MB-29)

**No existing number changes.** The scenario file moves to version 43 for
the optional `approach` of a docking. A docking without it builds the same
simulation as before.

- **Affected:** only scenarios that have an approach. Each template's saved
  text changes in its `schema_version` line only, so its hash changes.
- Checked with `tests/test_approach.py`, `tests/gui/test_docking_editor.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: schema version 42, contact studies (decisions MB-19 to MB-24)

**No existing number changes.** The scenario file moves to version 42 for
the list `contact_studies`. A study is beside the run: also a scenario that
has one gives the same run as before.

- **Affected:** no run. Each template's saved text changes in its
  `schema_version` line only, so its hash changes.
- Checked with `tests/test_contact.py`, `tests/gui/test_contact_editor.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: schema version 41, docking and separation (decisions MB-13 to MB-18)

**No existing number changes.** The scenario file moves to version 41 for
the list `dockings`. It is new and opt-in: a scenario without it builds
the same simulation as before.

- **Affected:** only scenarios that have a docking. Each template's saved
  text changes in its `schema_version` line only, so its hash changes.
- Checked with `tests/test_docking.py`, `tests/gui/test_docking_editor.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: schema version 40, deployment (decisions MB-9 to MB-12)

**No existing number changes.** The scenario file moves to version 40 for
six new values of the segments of arms and booms: what moves the joint,
its latch, and solar cells. Their defaults do what version 39 did.

- **Affected:** only scenarios that use the new values. Each template's
  saved text changes in its `schema_version` line only, so its hash
  changes.
- Checked with `tests/test_arms.py`, `tests/gui/test_arms_editor.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: solar panels on drives on eight more satellites (decisions SM-12, SAD-13 and SAD-14)

**Numbers change in templates 06, 26, 35, 36, 48 and 52.** Their solar
panels were fixed to the body. They hang on solar array drives now and
follow the Sun, as the owner asked on 2026-12-28 ("All of them"). The
satellites of 03 and the relay of 49 have drives too, but these templates
move each satellite as a point. Their runs give the same results, number
for number.

- **Power:** templates 26, 35, 36 and 48 keep 1.0 m² of cells. Before,
  the cells looked away from the Earth. Now 0.9 m² of them turns to the
  Sun, so the satellites make about twice the energy. Each small
  drive needs 2 W (an estimate).
- **Attitude:** the wings are bodies of their own that flex a little, so
  the inertia and the gains that follow from it change. The pointing
  stays the same.
- **Detumbling, template 52:** the wings sit further out on their drives.
  That makes the satellite about 10 % harder to turn, so the torque rods
  need longer. With the drives held still it is 119.5 min. The run has the
  Sun now, because the drives need it. So it also reports the Earth's
  shadow.
- **Temperatures:** the wings face the Sun for the whole sunlit part of
  the orbit, so they get hotter. The bus of 26, 35 and 36 is 2 to 3 K
  warmer. In 48 the bus would be about 1 K warmer. In 8 of the 20 hot runs
  of its Monte Carlo the batteries would pass their 30 °C. So its
  two radiators are 4 % larger, and the bus stays within 1 K of before.
- **Budgets:** template 03 has 10 W more in its power budget for two
  drives, and template 26 has 4 W more.

| Template | Quantity | Before | After |
|---|---|---|---|
| 03 | Power in service, and at the source with margins | 1.68 and 2.37 kW | 1.69 and 2.39 kW |
| 06 | Gains K and P | 0.466 N m, 4.00 N m s | 0.539 N m, 4.62 N m s |
| 06 | Highest control torque about one axis | 0.226 N m | 0.262 N m |
| 26 | Mean net power of the battery | 49.7 W | 156.9 W |
| 26 | Lowest battery charge, of 300 Wh | 235.1 Wh | 252.6 Wh |
| 26 | Highest wheel speed | 65.8 rad/s | 66.9 rad/s |
| 26 | Camera, over all cases | 3 to 7 °C | 6 to 10 °C |
| 26 | Avionics, over all cases | -5 to 1 °C | -3 to 3 °C |
| 26 | Battery, over all cases | 16 to 21 °C | 19 to 23 °C |
| 26 | Wings, over all cases | -57 to 85 °C | -64 to 89 °C |
| 35 | Mean net power of the battery | 33.6 W | 135.7 W |
| 35 | Lowest battery charge, of 300 Wh | 225.0 Wh | 246.1 Wh |
| 35 | Highest wheel speed | 96.5 rad/s | 98.6 rad/s |
| 35, 36 | Camera, over all cases | 12 to 16 °C | 14 to 18 °C |
| 35, 36 | Battery, over all cases | 21 to 24 °C | 23 to 27 °C |
| 48 | Radiators +z and -y | 0.091 and 0.217 m² | 0.095 and 0.225 m² |
| 36 | Mean net power of the battery, `eo-a` | 33.3 W | 135.0 W |
| 36 | Lowest battery charge, `eo-a`, of 300 Wh | 225.0 Wh | 247.2 Wh |
| 36 | Highest wheel speed | 96.5 rad/s | 98.6 rad/s |
| 48 | Bus in standby, nominal and cold | 6.3 and 4.8 °C | 6.7 and 5.2 °C |
| 48 | Bus, hot at begin and at end of life | 19.5 and 27.5 °C | 19.6 and 27.7 °C |
| 48 | Bus, cold safe mode | -7.0 °C | -6.2 °C |
| 48 | Focal plane, hot end of life, of 35 °C | 32.5 °C | 32.5 °C |
| 48 | Units out of range in cold safe mode | mirror, focal plane, tank, lines, thruster | mirror, focal plane, tank, thruster |
| 48 | Size of each battery heater | 5.8 W | 5.5 W |
| 48 | Mean net power of the battery | 49.9 W | 169.7 W |
| 48 | Lowest battery charge, of 300 Wh | 236.6 Wh | 255.3 Wh |
| 48 | Highest wheel speed | 88.0 rad/s | 91.6 rad/s |
| 52 | Time to detumble | 102 min | 121 min |
| 52 | Highest wheel speed | 57.5 rad/s | 59.4 rad/s |

**A plan of Run › Plan can change for your own scenario** (decision
SAD-14), when a satellite has solar arrays that make power. The planner
left out their power and the load of their drives, so the planned battery
was too low. Without the fix, templates 35 and 36 would plan an empty
battery. A satellite without solar arrays gets the same plan as before.

Checked with `tests/test_template_claims.py` and with
`tests/test_operations_attitude_resources.py`, which compares the planned
energy of the wings with a run. In one orbit of template 26 it is 358 Wh
in the plan and 359 Wh in the run.

## 2026-12-28: schema version 39, arms and booms (decisions MB-1 to MB-8)

**No existing number changes.** The scenario file moves to version 39 for
the spacecraft lists `hinged_segments` and `sliding_segments`. They are
new and opt-in: a scenario without them builds the same simulation as
before.

- **Affected:** only scenarios that have segments. Each template's saved
  text changes in its `schema_version` line only, so its hash changes.
- Checked with `tests/test_arms.py`, `tests/gui/test_arms_editor.py`,
  `tests/test_scenario_hashes.py` and the golden files, which do not
  change.

## 2026-12-28: meshed thermal parts follow their group (decision MG-1)

**Numbers change only in a scenario with a meshed thermal part in a
group that is moved, turned or on a joint.** The mesh left out the place
of the group. The defect was found by reading the code.

- **Affected:** the temperatures, the heat flows and the view factors of
  that part, and of the parts that it sees or shades. No template and no
  golden file changes.
- **Example:** a 0.5 m plate in a group 2 m out along +y, turned 30 deg
  about z. The centre of its elements was at y = 0 m and is at 2 m. The
  outside of its +y face looked along (0, 1, 0). It looks along
  (-0.5, 0.866, 0) now, as the drawn part does.
- **Temperatures:** the +y solar array of template 33, turned by 45 deg
  about the body's y axis with a group. Its highest temperature in the
  nominal case was 87.4 degC and is 58.7 degC. Its mean was 36.3 degC and
  is 15.5 degC. The old values were those of the array without the turn.
- **Check:** the test compares the corners of the elements with the
  vertices of the drawn part, to 1e-12 m.

## 2026-12-28: a detailed satellite in every template (PR #626, decisions SM-1 to SM-11)

**Numbers change in the templates with an attitude, a thermal model, a
budget or a surface model.** Every template has a new 3D model with its
own shape, payload and equipment. The owner saw one new model with its
changed results on 2026-12-28 and chose "Yes, build the rest like this".
The models set the mass properties and the surfaces, as before
(decision MDL-2). No equation of the app changes. A scenario of your own
gives the same results as before, but for the two items at the end.

- **Orbit-only templates:** the trajectories do not change. The stored
  inertia does, and such a run does not use it.
- **Orbits of the other templates:** the new surfaces change drag and solar
  pressure a little. The largest shift is about 4 m, in 34. In 26, 35 and
  36 it is about 2 m.
- **Dry mass:** unchanged, but for templates 33 and 34. Those go from 148
  to 150 kg, because the tank and its thrusters are parts now.
- **Inertia:** the units sit where a satellite has them, and the wings are
  larger. So most moments of inertia rise. The gains that follow from the
  inertia move with them, and so does every attitude, rate, torque and
  wheel series.
- **Templates 23 and 33, thermal step:** 5 s instead of 10 s. The sheets
  of the wings are light, and the check of the step size asks for it.
- **Template 50:** the origin of the body axes is now the centre of mass.
- **Template 51:** the wings hang on modelled solar array drives, so their
  roots are 0.45 m further out. The energy of both wings, the battery
  charge and the times in the description stay the same.

| Template | Quantity | Before | After |
|---|---|---|---|
| 06 | Inertia, diagonal | 112.0, 117.3, 52.4 kg m² | 125.0, 148.4, 86.4 kg m² |
| 07 | Inertia, diagonal | 19.7, 19.7, 15.4 kg m² | 28.0, 27.9, 15.1 kg m² |
| 07 | Gains K and P | 0.07112 N m, 0.6096 N m s | 0.09198 N m, 0.7884 N m s |
| 07 | Delay margin, z axis | 21.69 s | 18.98 s |
| 21 | Inertia, diagonal | 100.3, 80.3, 80.9 kg m² | 151.8, 129.7, 92.1 kg m² |
| 26, 35, 36 | Facets | 8 | 38 |
| 27 | First mode of the wings | 0.26 Hz | 0.246 Hz |
| 28 | Inertia, diagonal | 133.8, 76.8, 118.0 kg m² | 138.0, 95.8, 103.0 kg m² |
| 32 | Inertia, diagonal | 135.1, 88.1, 118.9 kg m² | 148.9, 119.7, 98.5 kg m² |
| 48 | Radiators +z and -y | 0.080 and 0.207 m² | 0.091 and 0.217 m² |
| 48 | Bus, hot end of life | 27.6 °C | 27.5 °C |
| 48 | Bus, cold safe mode | -7.1 °C | -7.0 °C |
| 51 | Inertia, diagonal | 84.1, 84.1, 65.6 kg m² | 81.7, 101.2, 77.5 kg m² |
| 51 | Highest wheel speed | 5.10 rad/s | 5.87 rad/s |
| 51 | Highest control torque | 10.4 mN m | 11.7 mN m |

Two changes can reach a scenario of your own (decisions SM-5 and SM-6):

- A drawn cover within 25 mm over a face no longer shades that face. This
  holds for the thermal model and for the fields of view.
- Generate proposes one node per group for the parts that are not in the
  surface model, when a model has more than 40 parts. A thermal model
  that you have already does not change.

Checked with `tests/test_template_claims.py`, which compares each
template's description with its run. `tests/test_satellite_models.py`
and `tests/test_stock_models.py` check the models themselves. The script
`scripts/update_golden_outputs.py` listed every difference before it
wrote the golden files.

## 2026-12-27: the app runs on Basilisk 2.13.0 (decisions B213-1 to B213-11)

**Small changes in 25 of the 52 templates.** Basilisk 2.13.0 corrects
several of its models. The other 27 templates give the same numbers. No
file format changes, and a scenario needs no edit.

| What changes | How much | Why | Templates |
|---|---|---|---|
| Force and torque of solar pressure on a spacecraft with facets | 0.5 % smaller | Basilisk now uses the same sunlight as the app's other models, 1361 W/m² at 1 AU. It was 1368 W/m². | 21, 23, 26, 28, 32, 34, 35, 36, 43, 48 |
| Wheel speeds, magnetic dipoles and attitude that follow from it | less than 0.05 %; up to 1.8 % for the uncontrolled attitude of template 43 | The same | The same |
| First wheel momentum dump after the start | one flight software step earlier: 0.5 s instead of 1.5 s in template 12 | Basilisk 2.12 ignored the first request after a start. | 12 |
| Propellant that thrusters use | 0.6 % more: 17.57 g instead of 17.48 g in template 17 | The mass flow now follows the thrust that the engine gives, also while it builds up and dies away. | 17 |
| Late, small thruster pulses of a long pointing run | up to 22 s later in template 17. At a single moment the attitude then differs by up to 2.2°. The largest attitude error is the same. | The same | 17 |
| Noise of gyros and magnetometers | other random values, with the same statistics. | The seeds are now the same on Linux and on Windows. | 07, 20, 23, 26, 27, 28, 32 to 36, 41, 47, 48, 51 |
| Mean orbital elements | less than 0.0001 rad, in the mean argument of perigee | Basilisk corrected the change between mean and osculating elements. | 02, 08, 24, 39 |
| Delta-v and propellant of the mean element control | 0.003 %: 435.466 m/s instead of 435.480 m/s in template 24 | The same | 24 |
| End of a lifetime run | about 1 m in altitude | The same | 18, 42 |
| An angle of the orbit at the start of a full turn | 0° instead of 360°, which is the same direction | The same | 02, 24 |
| Commanded dipole of a magnetic rod, in single steps of 0.5 s | up to 0.9 A·m² in template 34, once up to the limit of 15 A·m² | Basilisk's matrix solver does not converge in a few steps. Both versions have such steps, but at other times. | 34 |
| Aerodynamic force and torque at the start of a run | the real value instead of 0, at the first point only | Basilisk writes the density at time 0 now. | 32 |

- The faults of Basilisk that the app corrects itself stay corrected. The
  attitude error of template 11 is the same on both versions.
- The app corrected the temperature of thermal sensors for a constant of
  Basilisk 2.12 that was 1.6 % too large. Basilisk 2.13.0 has the right
  constant, so this correction is gone and the temperatures are the same.
- Validation against GMAT, the IERS data and SOFA passes as before (V-01,
  V-02, V-04 to V-06). So do Basilisk's own tests of its atmosphere and
  magnetic field, and those of `sgp4` (V-07, V-08).
- The test bench for thruster firmware gives each pulse its full impulse
  now. A fault of Basilisk, in 2.12.0 and 2.13.0, lets the thrust drop
  after the opening ramp in some pulses. With 2.12.0 the bench reported up
  to 0.6 % too little. With 2.13.0 it would have been up to 7 %. Runs of a
  scenario use no such ramps.
- The golden files of the 25 templates are written again.
- Checked with the full suite on Basilisk 2.13.0.

## 2026-12-27: schema version 38, more stop events and finite burns (decisions SE-1 to SE-6, FB-1 to FB-8)

**No number changes for an existing scenario.** Schema version 38 marks the
scenarios that use what an older app refuses: a `propagate` step that stops
at one of the new events, or a `maneuver` step that is a finite burn.

- The periapsis, apoapsis and pass events stop at the same step as before.
- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of the templates are byte for byte the
  same.
- Checked with `tests/test_stop_events.py`, `tests/test_finite_burn.py`,
  `tests/test_mission_engine.py` and the full suite.

## 2026-12-27: schema version 37, B-dot detumble and template 52 (decisions BD-1 to BD-8)

**No number changes for an existing scenario.** Schema version 37 marks
the scenarios with a spacecraft `detumble`. Its torque rods take out the
body rate with the B-dot law. Then the wheels take over.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of the templates 01 to 51 are byte for
  byte the same.
- New template 52, a 150 kg microsatellite tumbling at 5.4 deg/s after
  separation, has a new golden file. Its detumble ends at 73 min. Then
  the wheels hold it within 0.02 deg of the orbit frame.
- Checked with `tests/test_detumble.py`, `tests/test_template_claims.py`
  and the full suite.

## 2026-12-27: runs with pulsed thrusters use rkf45 (known problem K-59, decisions TPI-1 to TPI-3)

**Results change for every run whose thrusters fire in pulses and that
chose rkf78, the default.** These are runs with thruster attitude control
or with wheel momentum dumping. Such a run now uses rkf45. A run without
thrusters does not change, and neither does a scenario file.

The flight software opens a valve at the start of a dynamics step. Most
pulses end inside that step. rkf78 estimates its error from derivatives at
the two ends of the step only, and there such a pulse cancels out. So rkf78
saw no error and gave each pulse the strength of 41/840 of a step, whatever
its length. rkf45 sees the pulse and splits the step.

The reference is the same run with a dynamics step 10 times shorter
(templates 11 and 17) or 20 times shorter (template 12), and the flight
software at its own rate.

| Template | Result | Before (rkf78) | After (rkf45) | Reference |
|---|---|---|---|---|
| 11 | attitude error at 30 s | 73.64° | 57.83° | 57.83° |
| 11 | attitude error at 60 s | 37.56° | 20.21° | 20.20° |
| 11 | attitude error at 120 s | 5.27° | 12.51° | 12.51° |
| 11 | total valve time | 9.82 s | 17.51 s | 17.76 s |
| 12 | largest attitude error | 12.31° | 12.38° | 12.38° |
| 12 | attitude error at 120 s | 9.78° | 9.83° | 9.83° |
| 12 | norm of the wheel speeds at 860 s | 464.24 rad/s | 463.66 rad/s | 463.66 rad/s |
| 17 | attitude error at 60 s | 20.10° | 20.19° | 20.20° |
| 17 | attitude error at 120 s | 12.38° | 12.50° | 12.50° |
| 17 | propellant used | 16.39 g | 17.48 g | 17.51 g |

- Template 11 changes most: its thrusters were too weak at first, so the
  spacecraft now turns faster. Template 17 is the same spacecraft with a
  tank. It was nearly right before, but only by chance: with the tank,
  rkf78 did split these steps.
- After about 5 minutes the spacecraft only drifts between the limits of
  the thruster control. The exact times of the later pulses then depend on
  small differences, also in the reference (template 11 at 860 s: 1.79°,
  reference 1.20°).
- The golden files of templates 11, 12 and 17 are written again. The other
  48 are byte for byte the same.
- Template 17's description now gives the propellant that the run uses. So
  its recorded file hash changes too.
- Checked with `tests/test_thruster_pulse_integrator.py` and the full suite.

## 2026-12-26: ray-traced arrays without the wings drawn for them (known problem K-57, decision MA-05)

**Results change only for a thermal model with ray-traced Arrays whose 3D
model draws the same fixed solar wings.**
The panel of the array was inside the drawn wing. It got no sunlight and
saw no space. The parts drawn for a traced array now leave the scene.

- Template 27 with all ray tracing on: the wings were at about -256 °C,
  and are now between -72 °C and +90 °C.
- No template uses the option, so the golden files are byte for byte the
  same. The option is off by default.
- Checked with `tests/test_thermal_moving_arrays.py`.

## 2026-12-26: schema version 36, a spacecraft's own flight software modules and modes (decisions FCM-1 to FCM-8)

**No number changes for an existing scenario.** Schema version 36 marks the
scenarios that use one of three new optional parts: a spacecraft's
`flight_software`, the `commands` of a software-in-the-loop run, and a
firmware project's own build commands.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of the templates are byte for byte the
  same.
- Checked with `tests/test_fsw_chain.py`, `tests/test_sil_commands.py`,
  `tests/test_fil_own_build.py` and the full suite.

## 2026-12-26: schema version 35, gravity and magnetic fields beyond the Earth (decisions GF-1 to GF-6)

**No number changes for an existing scenario around the Earth or Mars.**
Schema version 35 marks the scenarios that use what an older app refuses:
a gravity degree above 0 around the Moon, Venus, Mercury or Jupiter, and
magnetic devices around Mercury or Jupiter. The file has no new field.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of the templates are byte for byte the
  same.
- The Walker and formation generators use the J2 of the field that the
  run flies (decision GF-5). For the Moon, Venus, Mercury and Jupiter that is
  the J2 of the new files.
- **Copy as script** now also passes the order of the gravity field. A
  script of a scenario with an order below its degree flew the full
  field; it now flies what the app flies.
- Checked with `tests/test_gravity_field.py`,
  `tests/test_magnetic_dipole.py` and the full suite.

## 2026-12-26: schema version 34, Earth albedo and infrared pressure (decisions ERP-1 to ERP-8)

**No number changes for an existing scenario.** Schema version 34 adds a
spacecraft's `earth_radiation_pressure`, the push of the sunlight the
Earth reflects and of the infrared it emits. It is off unless set, and a
scenario without it saves and runs as before.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of the templates are byte for byte the
  same.
- The facets' radiation-pressure law moved into its own function
  (`facet_shadowing.radiation_force_torque`), shared with the new force.
  The arithmetic is the same, so the shadowed facets' results are the
  same.
- With it on, template 22 (550 km) gets a mean acceleration of
  1.34e-8 m/s^2 (at most 2.33e-8), 36 % of its mean solar pressure. After
  its one day the position differs by 0.53 m from the run without it.
- Checked with `tests/test_earth_radiation_pressure.py` and the full
  suite.
## 2026-12-26: budgets section version 4, the run's use of the budgets (decisions B-27, B-36)

**No number changes for an existing scenario.** Version 4 of the
`budgets` section adds two optional parts: `run` (the system modes as the
run's bus load) and `link_tables` (an Eb/N0 value and an attenuation table
for the downlink). A section without them runs as before. The scenario's
own schema version does not change.

- Templates 03, 23, 26 and 38 have a `budgets` section. They change only
  on its `version` line, and `tests/data/scenario_hashes.json` has their
  new hashes. The golden files of all templates are byte for byte the
  same.
- An older app refuses a version 4 section.
- The operations planner's battery prediction counts the hold power of
  each activity, but only for a spacecraft whose run draws the system
  modes.
- Checked with `tests/test_power_modes.py`, `tests/test_link_tables.py`,
  `tests/test_scenario_hashes.py`, the golden files and the full suite.

## 2026-12-26: schema version 31, solving for values (UXR-S6, decision TG-1)

**No number changes for an existing scenario.** Schema version 31 adds
the optional `solve` section and the command `spacemissionstudio solve`,
which finds values that meet goals after labelled Mission Sequence
commands. A scenario without the section saves and runs as before.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of templates 01 to 50 are byte for
  byte the same.
- A Mission Sequence run now also keeps the exact state of every
  spacecraft after each labelled command. It reads the integrator's
  state and changes nothing in the run.
- Checked with `tests/test_solve.py` and the full suite. On GMAT's
  Hohmann transfer sample the burns are the two-body Hohmann burns
  within 0.002 m/s. On a Lambert transfer the burn is Basilisk's.

## 2026-12-26: schema version 29, the parameter sweep (UXR-S4, decision PS-1)

**No number changes for an existing scenario.** Schema version 29 adds
the optional `sweep` section and the command `spacemissionstudio sweep`,
which flies one run per point of the section. A scenario without the
section saves and runs as before.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again, as at every
  schema step. The golden files of templates 01 to 50 are byte for
  byte the same.
- A sweep point is a plain run of the scenario with its values written
  in. Its outcomes are those of a Monte Carlo run of the same scenario.
  `tests/test_sweep.py` checks that a point flown again gives the
  outcomes the sweep kept.
- Checked with `tests/test_sweep.py`, `tests/test_scenario_hashes.py`
  and the full suite.

## 2026-12-26: schema version 28, orbit elements on the central body's equator (audit SIM-07, decision EF-1)

**No number changes for an existing scenario.** Schema version 28 adds
`orbit.element_frame` ("eme2000", the default and what every older file
means, or "body_equator"). Only an orbit that sets "body_equator" is
placed and reported differently: its elements are referred to the
central body's equator at the epoch.

- The templates change only on their `schema_version` line, and
  `tests/data/scenario_hashes.json` is recorded again (100 values), as
  at every schema step. The golden files of templates 01 to 50 are byte
  for byte the same.
- Example (`tests/test_body_frames.py`): a 500 km Mars orbit with
  inclination 90° and node 30° on Mars' equator at 2030-01-01. Its orbit
  normal is square to Mars' pole (to 1e-12). The same numbers as
  EME2000 elements give an orbit far from polar.
- Checked with `tests/test_body_frames.py`,
  `tests/gui/test_orbit_ic_widget.py`, `tests/test_scenario_hashes.py`
  and the full suite.

## 2026-12-25: template 03 has a propellant budget for 15 years with a graveyard disposal (follow-up FU-TD)

**Template 03's propellant budget changes; its run does not.** The template
had no budget settings, so the budget took the defaults: 5 years and an
uncontrolled re-entry, which from GEO is a 1480.9 m/s burn and 585.1 kg of
propellant. It now asks for 15 years and the GEO graveyard orbit (AD10
Sec. 6.3.1.3): 253 km up, 9.19 m/s and 2.45 kg. With the 45-day run the
budget is 546 m/s and 143 kg, 499 m/s of it north-south (552 m/s and 145 kg
without Earth orientation data, as in the tests). The template also
gets an equipment list of 17 items in three modes, held by its 3D model.

A budget from a run without drag no longer notes that the run's MSFC
percentile is not AD10's 95th: the percentile only sets the density. Before,
the budgets of templates 03 and 46 had that note.

Outputs affected: `budget/geo-sat-1` in template 03's golden file (the
disposal row, the residual and uncertainty rows, the iterations, the
notes) and `budget/raise-sat/notes` in template 46's (the note). Checked with `tests/test_template_claims.py` (template 03's budget)
and `tests/test_propellant_budget.py`.

## 2026-12-25: wheel jitter with flexible solar arrays (follow-up FU-WJ, decision WJ-9)

**The wheel jitter estimate changes for a spacecraft with flexible solar
arrays and a known wheel speed.** It was the rigid hub's swing; now it is
the hub's swing with the arrays' first modes at the wheel's frequency
(`engine.wheel_jitter.flexible_amplitude_rad`). It reaches **Add Wheel
Jitter** in the pointing budget and `spacemissionstudio wheel-jitter`.
A run's results do not change.

- No template has both a wheel speed and flexible arrays, so no
  template's estimate changes (template 27's wheels start at rest).
- Template 27 with rw-1 at 15.6 rpm (0.26 Hz) and `U_d` 1e-6 kg·m²: the
  largest swing was the rigid hub's; it is now 21.8 times that. At
  6000 rpm the swing is within 0.1 % of that at 60000 rpm.
- Checked with `tests/test_wheel_jitter.py` (the low-frequency limit
  equals the rigid spacecraft's swing to 1e-4).

## 2026-12-25: schema version 26, end stops, two-axis drives and drive power for solar arrays (follow-up FU-SAD, decisions SAD-8 to SAD-10)

**No number changes for an existing scenario.** Schema version 26 adds
five optional fields to a solar array, each written only when set:
`drive_min_angle_deg`, `drive_max_angle_deg`,
`drive_elevation_limit_deg`, `drive_initial_elevation_deg` and
`drive_power_w`, and the drive `sun_tracking_two_axis`. No template sets
them; an array without them is built as before.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- For a two-axis array, `deflection` is the flexing about the drive's
  tip (`drive_elevation`), not the panel's whole angle about its hinge.
- Checked with `tests/test_array_drive.py` (end stops hold a drive at
  +-20 deg where the best angle is 156 deg; two axes take the Sun angle
  from 64 deg to under 0.05 deg; a 6 W drive takes 1.44 Wh from the
  battery in 864 s), `tests/test_scenario_hashes.py` and the golden
  outputs (unchanged).

## 2026-12-25: schema version 25, body-fixed antennas and store-and-forward on links (follow-up FU-XL, decisions XL-7, XL-8)

**No number changes for an existing scenario.** Schema version 25 adds
five optional fields to a link, each written only when set:
`tx_antenna_boresight_b`, `tx_antenna_beamwidth_deg`, the `rx_` pair
and `forward_from`. No template sets them.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- Checked with `tests/test_links.py`, `tests/test_scenario_hashes.py`
  and the full suite.

## 2026-12-25: a link's contacts are events (decision XL-9)

**Template 49 lists nine more events; no number moves.** Each span a
scenario link closes is now a link contact on the Timeline, with the
data sent in it. In the baseline's 6 hours: leo-to-relay 5 contacts
(0 to 1665 s, 84.0 Gbit; then 160.5, 162.0, 169.5 and, cut by the end,
39.0 Gbit), the formation crosslink and relay-to-ground one each over
the whole span (21.6 and 2160.0 Gbit), the uplink 2 (0.031 and
0.019 Gbit). Events: 13 before, 22 after. The headline figures don't
count a link as a spacecraft. Checked with
`tests/test_golden_outputs.py`; the baseline of 49 was rewritten.

## 2026-12-25: close approaches between two spacecraft are events (decisions PX-11, PX-12)

**Four templates list one more event; no other number moves.** A run
with two spacecraft or more now lists a close approach while two of
them are nearer than `results.proximity_event_range_m` (1 km), once
for each pair.

- Template 04: leo-01-01 and leo-02-02 start at the same point, where
  their planes cross, and are within 1 km from 0 to 15 s (closest
  0.0 m). Events: 26 before, 27 after.
- Templates 21 (rods-off and rods-on), 40 (ep-sat and twin-sat) and 47
  (healthy-sat and faulty-sat) compare two copies of one spacecraft that
  start together: one close approach each, from the start (closest
  0.0 m). Events: 8 to 9, 8 to 9 and 2 to 3.
- Templates 05, 24, 29, 36, 39 and 49 keep their events: their pairs
  stay more than 1 km apart in the baseline's 6 hours.

Checked with `tests/test_golden_outputs.py` on the ten templates with
two spacecraft or more; the baselines of 04, 21, 40 and 47 were
rewritten.

## 2026-12-25: schema version 23, the firmware projects (firmware in the loop slice FIL-11, decisions FWS-1 to FWS-10)

**No number changes** (the golden files of templates 01 to 50 are byte
for byte the same: no template has a firmware project). Schema version
23 adds the optional section `firmware`, written only when the scenario
has a project.

- The templates change only on their `schema_version` line. As at
  every schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
  again, 100 values).
- Checked with `tests/test_fil_schema.py`, `tests/test_migrations.py`,
  `tests/test_scenario_hashes.py` and the full suite.

## 2026-12-25: rkf45 takes its own tolerance, 1e-12 (decision RKT-1)

**rkf45 runs move slightly; no template uses rkf45, so no example result
and no golden output moves.** rkf45 shared rkf78's relative tolerance of
1e-10. It now has its own parameter, `dynamics.rkf45_relative_tolerance`,
at 1e-12. Burki agreed on 2026-12-25.

- **Values.** The test orbit is a 700 km Sun-synchronous orbit with
  degree-8 gravity, drag, SRP, the Sun and the Moon. Largest position
  difference in ten days from dp87 at 10 s: at a 30 s step 286 m before,
  2.5 m after; at 60 s 305 m before, 1.5 m after; at 10 s 1.2 m both.
- **Cost.** A run takes about 1.3 times as long at 30 s and 60 s, and
  1.07 times at 10 s.
- **Two-body.** One day at 7000 km: 6 cm off Kepler's solution at 60 s,
  against 3.8 m before.
- **Checked by** `tests/test_prince_dormand.py`: rkf45 at 60 s is within
  1 m of the reference over two days (0.05 m; 13.0 m before).

## 2026-12-25: the on-board attitude and Sun estimates are recorded (42 review I42-19; decisions VW-1 to VW-12)

**No number changes.** A spacecraft with navigation error records two
more series for the 3D view's on-board estimates:
`<sc>.navigation_error.believed_attitude_sigma_BN` and
`<sc>.navigation_error.believed_sun_heading_body`.

- Templates 07, 23, 26, 35, 36 and 41 have navigation error. Their golden
  files gain these series and nothing else changes.
- Checked with `tests/test_golden_outputs.py`,
  `tests/gui/test_mission_view.py` and the full suite.

## 2026-12-25: schema version 22, facets shaded by the 3D model (42 review I42-16; decisions FS-1 to FS-9)

**No number changes for an existing scenario** (the golden files of
templates 01 to 50 are byte for byte the same). Schema version 22 adds a
spacecraft's `facet_shadowing`. It is new and opt-in: a scenario without
it builds Basilisk's facet effectors as before.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- Nothing shades a lone box (template 07 with only its bus). There the
  pressure equals that of Basilisk's facet effector to 1e-6. The drag
  equals it to 0.1 % over 600 s.
- Template 23 with `facet_shadowing`, flown for 3000 s: the bus and
  wings shade 7.5 % of the area toward the flow (at most 21 %).
  They shade 0.4 % of the area toward the Sun (at most 12 %). The position
  at the end moves by 0.05 m.
- Checked with `tests/test_facet_shadowing.py`,
  `tests/test_golden_outputs.py` and the full suite.

## 2026-12-20: schema version 21, the Jacchia-Roberts atmosphere (42 review I42-14; decisions JR-1 to JR-7)

**No number changes for an existing scenario** (the golden files of
templates 01 to 50 are byte for byte the same). Schema version 21 adds
the `space_weather.atmosphere_model` value `jacchia_roberts`, GMAT's
model ported. It is new and opt-in: a scenario without it builds the
same modules as before.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- The density equals that of GMAT's own functions, compiled unchanged,
  to 1e-12 on 36 cases from 80 to 2600 km
  (`tests/data/jacchia_roberts_gmat.json`).
- Template 18 without its station keeping, flown for one day: the
  semi-major axis falls 3766 m with NRLMSISE-00 and 3786 m with
  Jacchia-Roberts.
- Checked with `tests/test_jacchia_roberts.py`,
  `tests/test_golden_outputs.py` and the full suite.

## 2026-12-20: schema version 20, propellant slosh (42 review I42-10; decisions SL-1 to SL-6)

**No number changes for an existing scenario** (the golden files of
templates 01 to 50 are byte for byte the same). Schema version 20 adds
the spacecraft list `slosh`. It is new and opt-in: a scenario without it
builds the same modules as before, with the same hub mass and inertia.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- Template 32 (300 kg) got a 4 kg spring-mass mode at 0.2 Hz, undamped,
  started 2 cm off. The mass oscillates at 0.2015 Hz, a little above the
  held-hub frequency, as the free hub moves too. Its amplitude stays
  within 20.14 mm over 120 s.
- Checked with `tests/test_slosh.py`, `tests/gui/test_slosh_editor.py`,
  `tests/test_golden_outputs.py` and the full suite.

## 2026-12-20: schema version 19, spin-stabilised and momentum-bias modes and control moment gyros (42 review I42-09, I42-11; decisions ATM-1 to ATM-8)

**No number changes for an existing scenario** (the golden files of
templates 01 to 50 are byte for byte the same). Schema version 19 adds
the `fsw_mode` values `spinStabilised` and `momentumBias` and the
actuator kind `control_moment_gyro`. Each is new and opt-in: a scenario
without them builds the same modules as before.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- Template 32 was flown as a spinner: 5 rpm about x, started at 3.8 rpm
  with the axis 90 deg from its target. It reaches 4.97 rpm with the axis
  2.4 deg from the target in 1.7 h. As a momentum-bias spacecraft started 10 deg
  off in roll, its roll and yaw error falls to 0.03 deg in 3.6 h. With
  four CMGs it slews 23 deg and holds within 1e-3 of the commanded MRP.
- Checked with `tests/test_attitude_modes.py`, `tests/test_golden_outputs.py`
  and the full suite.

## 2026-12-20: schema version 18, three more sensors and star tracker blinding in the loop (42 review I42-07, I42-08; decisions SEN-1 to SEN-8)

**No number changes for an existing scenario** (the golden files of
templates 01 to 50 are byte for byte the same). Schema version 18 adds
the sensor kinds `gnss_receiver`, `fine_sun_sensor` and `accelerometer`
and the optional `navigation_error.blinded_drift_deg_h`. Each is new
and opt-in: a scenario without them builds the same modules as before.

- The templates change only on their `schema_version` line, which
  changes each template's saved text and `scenario_sha256`
  (`tests/data/scenario_hashes.json` is recorded again, 100 values).
- A run with `blinded_drift_deg_h` set changes its attitude while every
  star tracker is blinded: on template 32 with a drift of 10 deg/h, the
  added navigation error reaches 7.6 deg over a 45.6 min blinded period
  (`engine.blinded_navigation`).
- Checked with `tests/test_sensor_models.py`, `tests/test_golden_outputs.py`
  and the full suite.

## 2026-12-20: rkf45 takes the eclipse and the air density at mid-step (decision MSE-4)

**rkf45 runs with an eclipse or drag change slightly; no template uses
rkf45, so no example result and no golden output moves.** Three models
now read the state moved half a step on, as for rkf78 (entry below):
the eclipse, the geodetic proxy and the wind. The
sunlight, density and power series are stamped half a step before their
step.

- **Values.** The test orbit is a 700 km Sun-synchronous orbit with
  degree-8 gravity, drag, SRP, the Sun and the Moon. Largest position
  difference in ten days from dp87 at 10 s: at a 10 s step 54.8 m before, 1.2 m after; at 30 s
  117.9 m before, 286.2 m after; at 60 s 32.8 m before, 304.6 m after.
- **Why 30 s and 60 s rise.** That is rkf45's own error at the relative
  tolerance of 1e-10. At 1e-13 it was 0.7 m at 30 s and 4.2 m at 60 s.
  The half-step lag pulled the other way and hid part of it.
- **Checked by** `tests/test_prince_dormand.py`: rkf45 at 10 s is
  within 0.5 m over two days (0.06 m; 2.2 m before).
- **Also** the dp87 step warning and the integrator tooltip are
  current: 380 m at 300 s for dp87, 8.6 m at 60 s for rkf78.
  They still had the figures from before the rkf78 fix (479 m and 3.5 km).

## 2026-12-20: rkf78 takes the eclipse and the air density at mid-step (decisions MSE-1, MSE-2)

**Every rkf78 template with an eclipse or drag changes slightly; rkf45,
RK2 and Euler do not.** The eclipse model and the atmosphere ran on the
state of the start of the step, half a step behind the orbit they act
on. For rkf78 that was a bias on SRP and drag (found in the dp87 work,
decision LRI-2). Burki agreed on 2026-12-20 that rkf78 results may move.

- **The physics** (MSE-1). With rkf78, as with dp87, the eclipse, the
  atmosphere's geodetic proxy and the wind model read the state moved
  half a step on a Kepler orbit (`engine/mid_step.py`). Ten days of a
  700 km Sun-synchronous orbit with drag, SRP and the Sun, against dp87
  at 10 s: rkf78 at 60 s was 338 m off before and 0.5 m after; at 10 s,
  56 m before and 0.0 m after.
- **The stamps** (MSE-2). The sunlight, density and power series are
  stamped half a step before their step instead of a full step. The
  first sample stays at 0. Eclipse events move with them. Template 08's
  first eclipse, 1285 to 3435 s before, is 1290 to 3440 s after (10 s
  step). Template 42 (30 s step): 1575 to 3735 s before, 1590 to 3720 s
  after; its Eclipse time 143.0 min before, 143.5 min after. dp87 runs
  were stamped a full step early since dp87 was added; they are now
  stamped half a step early, like rkf78.
- **Other values.** Template 18 over 14 days: Mean semi-major axis
  change 6.61592 km before, 6.61587 km after; Eclipse time 7785.0 min
  before, 7789.0 min after. Template 26: Eclipse
  time 140.8 min before, 140.7 min after; its thermal hot margins move
  by less than 0.001 K. No Monte Carlo draw moves: the mid-step model has
  no random seed (decision MSE-3).

Checked with `tests/test_prince_dormand.py`, `tests/test_state_timing.py`,
`tests/test_golden_outputs.py` (every rkf78 template recorded again) and
the full suite.

## 2026-12-20: schema version 24, more libration-point orbits and their station keeping (follow-up FU-LP, decisions LP-15 to LP-22)

**No number changes for an existing scenario** (the golden files of
templates 01 to 50 are byte for byte the same: the L1 and L2 halo and
Lyapunov orbits are found as before). Schema version 24 adds the points
L3, L4 and L5, the families `lissajous` and `short_period`, and two
`orbit.libration_*` fields written only for a Lissajous orbit
(`libration_y_amplitude_km`, `libration_z_phase_deg`). It also adds the
spacecraft block `libration_station_keeping`, written only when set
(decision LP-21), so a scenario without it saves as before.

- The templates change only on their `schema_version` line. As at
  every schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
  again, 100 values).
- `engine.libration.rotating_offset_m` now subtracts the point's y as
  well as its x. It is 0 for L1, L2 and L3, so no result changes.
- Checked with `tests/test_libration_points_and_lissajous.py`,
  `tests/test_libration_station_keeping.py`,
  `tests/test_libration.py`, `tests/test_libration_scenario.py`,
  `tests/test_scenario_hashes.py` and the full suite.

## 2026-12-20: schema version 16, the Prince-Dormand 8(7) integrator (decisions LRI-1 to LRI-6)

**No number changes for a run with euler, rk2, rkf45 or rkf78** (the
golden files of templates 01 to 50 are byte for byte the same: the
mid-step environment and the exact orientation are built for dp87
only, decision LRI-2). Schema version 16 adds the value `dp87` of
`sim_settings.integrator`, for orbit-only runs.

- The templates change only on their `schema_version` line. As at
  every schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
  again, 100 values).
- New parameters: `dynamics.prince_dormand_relative_tolerance` (1e-12),
  `dynamics.prince_dormand_absolute_tolerance` (1e-8),
  `checks.long_step_prince_dormand_s` (600 s).
- Checked with `tests/test_prince_dormand.py`, `tests/test_config.py`,
  `tests/test_golden_outputs.py` and the full suite.

## 2026-12-19: schema version 15, attitude gains from bandwidth and damping (42 review I42-02 step 2, decisions GD-1 to GD-6)

**No number changes.** Schema version 15 adds a spacecraft's optional
`control_design`, the bandwidth and damping that its gains K and P were
worked out from, written only when set. The run applies K and P as
before; no template has a design.

- The templates change only on their `schema_version` line. As at every
  schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
  again, 100 values). The golden files are byte for byte the same.
- `control_margins.json` adds `design` for a spacecraft with one; a
  record without a design is as before.
- Checked with `tests/test_control_design.py`,
  `tests/gui/test_gain_design.py`, `tests/test_scenario_hashes.py`,
  `tests/test_golden_outputs.py` and the full suite.

## 2026-12-19: template 32 checks its star tracker for blinding (42 review I42-18, PR #513, decision SKY-8)

**Only template 32 changes, and only by new outputs: no number it gave
before moves.** Burki asked (2026-12-19) for exclusion angles on template
32's star tracker, so Results › Sky View and the sensor blinding
analysis have an example. The star tracker `st-1` gets
`exclusion_sun_deg` 30, `exclusion_earth_deg` 20,
`exclusion_moon_deg` 10 and `earth_atmosphere_km` 100, and
`model_analyses.sensor_blinding` is turned on.

- New series: `smallsat-1.blinding.st-1` and
  `smallsat-1.blinding.all_star_trackers`. New events: four blinding
  events (the run had one eclipse event, it now has five).
- Before: no blinding output. After: `st-1` is blinded by the Earth's
  limb for 48.3 % of the orbit (48.7 min), never by the Sun or the Moon.
  Results › Sky View gives the same 48.3 %.
- Every other series of template 32 is unchanged (the run already
  recorded the Sun and the Moon for its other model analyses). The
  template's saved text and `scenario_sha256` change
  (`tests/data/scenario_hashes.json`, one entry), and its golden file is
  rewritten (`scripts/update_golden_outputs.py --write 32_`: three
  differences, all additions).
- Checked with `tests/test_golden_outputs.py`,
  `tests/test_template_claims.py`, `tests/test_scenario_hashes.py` and
  the full suite.

## 2026-12-18: schema version 14, libration-point orbits (42 review I42-12, decisions LP-1 to LP-14)

**No number changes for a scenario without a libration-point orbit**
(the golden files of templates 01 to 49 are byte for byte the same: a
run records frame R only when a spacecraft flies such an orbit,
decision LP-13). Schema version 14 adds the orbit type
`libration_point` and six `orbit.libration_*` fields, written only for
that type.

- The templates change only on their `schema_version` line. As at
  every schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
  again, 100 values).
- New: template 50 and its golden files (a 0.25-day and a 120-day
  case).
- The long-step check uses `checks.long_step_libration_s` (600 s) when
  every spacecraft flies a Sun-Earth libration-point orbit.
- Checked with `tests/test_libration.py`,
  `tests/test_libration_scenario.py`, `tests/test_template_claims.py`
  and the full suite.

## 2026-12-18: schema version 13, the attitude timeline (decisions AT-1 to AT-8)

**No number changes.** Schema version 13 adds the optional fsw_mode
`"attitudeTimeline"` and `attitude_timeline` list. No template uses
them.

- The 49 templates change only on their `schema_version` line. As at
  every schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
  again, 98 values).
- Outputs affected: the scenario hash of every template run; nothing in
  the regression baseline (it leaves the scenario hash out). Checked
  with the full suite.

## 2026-12-18: Scenario schema version 12, links between two terminals, template 49 (decision XL-1)

**No computed number of an existing template changes. The scenario
hashes of the templates change.** The scenario file is now at schema
version 12. Version 12 adds the optional list `links`: radio links
between two terminals (spacecraft or ground stations), with range, range
rate, light time, Doppler shift and rate, in view, margin, link closed
and data volume as new series `link.<name>.<field>`. The migration from
11 to 12 sets the version and changes nothing else, as the steps to 6
to 11 did. A scenario without links saves no `links` key and records no
new series.

The 48 templates are saved at version 12. In each template file, only
the line `"schema_version": 11` changed to `"schema_version": 12`. No
existing template has a link. Both hashes of each template in
`tests/data/scenario_hashes.json` change (96 values), and template 49 adds
two. The file was recorded again with the computation of
`tests/test_scenario_hashes.py`.

| Template | Hash | Before (version 11) | After (version 12) |
|---|---|---|---|
| 01 two-body circular orbit | saved text SHA-256 | `6a725f003d6f...` | `4d56028b9a78...` |
| 01 two-body circular orbit | scenario SHA-256 | `f750e052c4cb...` | `bef3de40b371...` |
| 48 Earth observation detailed thermal | saved text SHA-256 | `cb72dadf8fc5...` | `ce5e2108c5f1...` |
| 48 Earth observation detailed thermal | scenario SHA-256 | `baa84afdce53...` | `fd90a8cb8562...` |

Template 49 (a relay in geostationary orbit, a formation crosslink and
an uplink) is new, with its own baseline
`tests/golden/49_relay_crosslinks_and_doppler.json`. Its numbers, from
its run: the link to the relay is in view 66.6 % of the day, with
4.7 to 6.7 dB of margin and up to 660 kHz of Doppler shift at 26 GHz;
the relay to Berlin has a fixed 38 610 km range and a 19.9 dB margin.

How it was checked: for each of the 48 templates, the version was set
back to 11 in the saved text at version 12. The text then gives the
recorded version 11 hash, and so does the canonical JSON. So the version
is the only difference. The golden output files of templates 01 to 48 do
not change (`scripts/update_golden_outputs.py` reports no difference).
The engine is checked by `tests/test_links.py`; the margin of the relay
to Berlin was also computed by hand (19.9 dB).

A file saved at version 12 does not open in SpaceMissionStudio 2.29.0 or
earlier. Every older file still opens.

## 2026-12-18: Sun-tracking solar arrays (42 review I42-05, decisions SAD-1 to SAD-7)

**No number changes for a scenario without a drive** (the golden files
are byte for byte the same: an array without a drive is built as
before). Schema version 11 adds a solar array's optional `drive`,
`drive_max_rate_deg_s` and `drive_initial_angle_deg`, each written only
when set; the 48 templates change only on their `schema_version` line.
As at every schema step, that line changes each template's saved text
and `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded
again, 96 values). A scenario with a drive records the new series
`<sc>.solar_array.<array>.drive_angle` and, when it tracks the Sun,
`.sun_angle`. Checked with `tests/test_array_drive.py` and the full
suite.

## 2026-12-18: the altitude sweep example uses the app's sweep (decision LS-7)

**Only `examples/altitude_lifetime_sweep.py` changes; no number the app
computes changes** (the golden files are byte for byte the same). The
owner asked that every example be recreatable in the app (2026-12-17).
The app now has the sweep (**End of Life › Lifetime against altitude**,
`engine.lifetime_sweep`), and the example calls it, so the two give the
same numbers. The example measured the altitude from 6378 km; the sweep
measures it from the equatorial radius that the app uses everywhere
(6378.1366 km), so each altitude is 0.14 km higher and lives a little
longer.

| Output | Quantity | Before | After |
|---|---|---|---|
| `examples/altitude_lifetime_sweep.py`, 400 km | lifetime | 2.67 years | 2.68 years |
| the same, 450 km | lifetime | 4.37 years | 4.38 years |
| the same, 500 km | lifetime | 6.84 years | 6.85 years |
| the same, 550 km | lifetime | 17.27 years | 17.29 years |

Checked by running the example before and after the change, and by
`tests/gui/test_lifetime_sweep_section.py::test_the_app_recreates_the_altitude_sweep_example`,
which compares the page's sweep with the example's.

## 2026-12-17: templates 33, 34 and 48 meshed (decisions TM-01 to TM-08, PR #492)

**Thermal results of templates 33, 34 and 48 change; every other
template's numbers are byte for byte the same** (their thermal sections
are lumped and take the unchanged dense path). The owner asked for
meshed thermal models and picked "Mesh templates 33, 34 and 48" on the
thread's decision card (2026-12-17). Their structure, arrays and
radiators are now cut into elements (TM-07): 33 and 34 at 0.1 m, the bus
walls conducting through two 0.5 mm aluminium face sheets; 48 at 0.2 m,
its panels through two 0.4 mm face sheets. A node's row now spans its
coldest to its hottest element, so the lumped node's single temperature
becomes a range, and heat that a unit puts into the wall it sits on stays
near it (the wall's spreading resistance), which warms that unit.

Thermal summary (golden spans, degC):

| Template, case, node | Before (lumped) | After (meshed) |
|---|---|---|
| 33 hot, bus | 14.05 to 14.40 | 3.63 to 21.93 |
| 33 hot, radiator | 10.07 to 14.06 | 10.93 to 19.79 |
| 33 hot, avionics (lumped, on the bus) | 15.53 to 16.99 | 21.41 to 22.88 |
| 33 hot, battery (lumped) | 24.21 to 24.24 | 21.49 to 21.51 |
| 33 cold safe mode, battery | 14.17 to 14.25 | 12.11 to 15.00 |
| 33 hot, arrays | -45.24 to 88.97 | the same (isolated, evenly lit) |
| 34 hot, bus | 17.30 to 18.07 | 10.27 to 24.04 |
| 34 hot, wings | -42.82 to 87.52 | -44.71 to 88.75 |
| 48 hot operational EOL, panel +x | 24.28 to 26.64 | 22.36 to 28.17 |
| 48 hot operational EOL, panel -z | 24.16 to 26.67 | 22.14 to 29.64 |
| 48 hot operational EOL, primary structure (lumped) | 26.74 to 27.06 | 27.43 to 27.73 |
| 48 cold safe mode, battery string 1 | 0.79 to 0.97 | 1.32 to 1.49 |

48's battery heaters are sized 5.88 W and 5.91 W in cold safe mode
(before: 6.18 W each; 5 W installed, as before). The heat flows and
radiator tables of the three templates change with the temperatures;
the shell's own conduction between two named nodes is labelled
`conductor mesh <part>`. 33's cold safe mode now takes 50 orbits to its
periodic start (before: 32): the battery heater cycles at its own pace,
and the meshed network is judged by its named nodes' means (TM-03).

Checked: a meshed bar against `Q dx / (k t W)`; the sparse solve against
the dense one (1e-6 K); very conductive shells against the lumped node
(0.01 K); energy residual of 33's hot case 5.4 kJ in 15.6 MJ; step check
0.48 K; `tests/test_thermal_mesh.py`. Solve times on this machine: 33
with heater sizing about 2 min (lumped 17 s); 48 about 7 min (lumped
about 4.5 min).

## 2026-12-16: thermal models on templates 23, 26, 35 and 36, and single-spacecraft card labels (decisions TD-W3-1 to TD-W3-4)

**No simulated output changes.** Wave 3 of Burki's "Enrich in place, in
waves" adds a thermal section to 23, 26, 35 and 36 (TD-W3-1, TD-W3-2).
Their thermal analysis is new, so their baselines gain a `thermal` part.
Their runs now record the Sun's and the Earth's positions (three
`ephemeris.*` series, three recorder seeds), as every thermal template's
do. Explain adds one note: which faces other parts can shade.

Thermal results (golden spans; nominal, hot and cold together):

| Template, node | Range [degC] |
|---|---|
| 23 battery, avionics | 16.4 to 19.7; -1.0 to 4.9 |
| 26 camera, avionics, battery | 4.8 to 8.5; -4.2 to 1.6; 17.6 to 21.1 |
| 35 camera, avionics, battery | 14.7 to 18.2; -1.1 to 4.4; 22.5 to 25.9 |
| 36 cameras of eo-a, eo-b, eo-c | 14.7 to 18.2; 15.2 to 18.7; 15.2 to 18.4 |

No case leaves a limit and no heater switches on. 23's run is shorter
than an orbit, so its cases start from the steady state and say so.

**Card labels change in templates 32, 33, 34 and 48** (TD-W3-4, a
defect). The run summary counted the recorded Sun and Earth as a second
spacecraft, so a single spacecraft's figures carried its name:
"microsat-1: Eclipses" becomes "Eclipses" (33), and likewise for
smallsat-1 (32), microsat-2 (34) and eo-thermal (48). The values are
unchanged.

| File | Before | After |
|---|---|---|
| `tests/data/scenario_hashes.json`, 23 | 027b80d2c1c3..., 7887fe47d73c... | 743ca5cc7bad..., d1823bd8d64d... |
| `tests/data/scenario_hashes.json`, 26 | 8691eacb7cab..., 33c95ef4884e... | 0f00996277af..., ae4708688bc5... |
| `tests/data/scenario_hashes.json`, 35 | 873390d30ef3..., 4876bafa1535... | 5664a3a643c1..., 8f34495e5522... |
| `tests/data/scenario_hashes.json`, 36 | 8c9b0478efcd..., 5797ca88ba81... | 9390a964b62a..., 5eb8cb7de5fc... |

Checked: every run series, event, warning and figure value of 23, 26, 32,
33, 34, 35, 36 and 48 compares equal to the develop baseline (only the
new ephemeris series, seeds, Explain note, thermal part and labels
differ). `build_26(detailed=False)` is unchanged, and template 48's
thermal results are identical.

## 2026-12-16: template 48 added (decisions DT-1 to DT-7)

No computed output of an existing template changes. Template 48 (an
Earth-observation microsatellite with a 39-node thermal model) is new,
with its own baseline: `tests/golden/48_eo_detailed_thermal.json` and its
hashes in `tests/data/scenario_hashes.json`. The thermal solver is not
changed.

Checked: the golden test of template 48 passes against the new baseline,
and `tests/test_scenario_hashes.py` and every other golden file are
unchanged.

## 2026-12-16: templates 04, 26, 27, 28, 32, 35, 36, 38, 41 and 43 in more detail (decisions TD-W2-1 to TD-W2-4)

**Numbers change in templates 04, 27, 28, 32, 35, 36, 38, 41 and 43.**
This is wave 2 of Burki's "Enrich in place, in waves" (see the wave 1
entry below).

What changed:

- **Gravity degree 80** in 04, 27, 28, 32, 35, 36, 38 and 43 (was 10),
  as in wave 1.
- **Flight hardware** in 27, 35, 36 and 41: the presets' datasheet sensors
  and four wheels in a pyramid. 35, 36 and 41 also take the sensors'
  navigation errors; 27 keeps the true attitude (TD-W2-2).
- **41's navigation errors** are the datasheet ones: attitude 8 arcsec a
  step within 24 arcsec, rate 1.5e-6 rad/s within 4.5e-6 rad/s.
- **04** has stations in Berlin and Santiago de Chile.
- **26** has an equipment list (TD-W2-3). No computed output of its run
  changes.

Outputs affected, before and after (golden spans):

| Template, output | Before | After |
|---|---|---|
| 04 `leo-01-01.position_N` last x, y, z [m] | -4155890.2751, -3395605.7096, -4599754.1531 | -4155892.1969, -3395606.8062, -4599769.7422 |
| 27 `flex-sat.position_N` last x, y, z [m] | 1295453.8694, 6792837.0124, -288223.6608 | 1295454.6225, 6792828.9689, -288258.0961 |
| 27 `flex-sat.rw_speeds` | 3 wheels | 4 wheels |
| 28 `octa-sat.position_N` last x, y, z [m] | -1319010.213, -6777164.0245, 574559.9736 | -1319011.8433, -6777151.225, 574636.8206 |
| 32 `smallsat-1.position_N` last x, y, z [m] | -1489246.5053, -6379019.9159, 2254051.1646 | -1489253.1559, -6379014.3551, 2254082.0611 |
| 35 `eo-micro.position_N` last x, y, z [m] | 765093.3023, -881707.3885, -6822674.9449 | 765100.943, -881492.3531, -6822743.0979 |
| 35 `eo-micro.rw_speeds` | 3 wheels | 4 wheels |
| 36 `eo-b.position_N` last x, y, z [m] | 1103355.4025, -380597.3456, -6822803.1387 | 1103255.343, -380399.4158, -6822815.6636 |
| 38 `eo-sat.position_N` last x, y, z [m] | 764544.9548, -882400.4267, -6822934.0951 | 764512.7509, -882528.7388, -6822927.3867 |
| 41 `sat-1.rw_speeds` last [rad/s] | 1.5726, -1.6301, 0.2366 (3 wheels) | 0.0789, -1.277, 0.1376, 1.4934 (4 wheels) |
| 43 `cyl-sat.position_N` last x, y, z [m] | 1295453.3382, 6792837.4952, -288219.1587 | 1295454.0913, 6792829.4517, -288253.5937 |

41's true pointing after 10 min stays within 0.015 deg of the velocity
frame (0.07 deg before). With the wider rate error of its "Try changing"
it reaches 0.24 deg (0.25 before). The plans of 35 and 36 keep the
numbers their descriptions give.

| File | Before | After |
|---|---|---|
| `tests/data/scenario_hashes.json`, 04 | 14a5a37ae99e..., 91cb95ca891b... | 752b02691d0a..., a064516c51bf... |
| `tests/data/scenario_hashes.json`, 26 | 03ccc4fa4dac..., c43baf29f939... | 8691eacb7cab..., 33c95ef4884e... |
| `tests/data/scenario_hashes.json`, 27 | b1fe936f0271..., 743857aff74b... | e1f244ba32c6..., c617b9464745... |
| `tests/data/scenario_hashes.json`, 28 | 3459d9114c71..., 80a892139a0d... | 72a5efbe8156..., 32e67e8f9852... |
| `tests/data/scenario_hashes.json`, 32 | 3f5c87228b16..., 3981df9f8214... | 9591819a5000..., 508125b9dd5b... |
| `tests/data/scenario_hashes.json`, 35 | a659563d5596..., e05ea9a98fd4... | 873390d30ef3..., 4876bafa1535... |
| `tests/data/scenario_hashes.json`, 36 | 5bd3756cdaab..., 25a842f313f5... | 8c9b0478efcd..., 5797ca88ba81... |
| `tests/data/scenario_hashes.json`, 38 | e5aa699b5738..., ff3c2fd3bbcf... | 61972adea994..., 1d9a87d7b16e... |
| `tests/data/scenario_hashes.json`, 41 | a7d204cbe29d..., cd3ffea55fb1... | 695645d92cea..., ff569e9e5b4c... |
| `tests/data/scenario_hashes.json`, 43 | 3108897323d7..., eb3b95a6ff36... | 75e9bd5b2810..., bea83ce6dcff... |

Checked: the claims tests of each template (`tests/test_template_claims.py`)
pass, including the new one for 04's stations. The golden outputs were
rewritten (`scripts/update_golden_outputs.py --write 04 26 27 28 32 35 36
38 41 43`); 26's are unchanged.

## 2026-12-16: templates 07, 19, 22, 23 and 26 in more detail (decisions TD-W1-1 to TD-W1-5)

**Numbers change in templates 07, 19, 22, 23 and 26.** Burki asked for
more detailed templates and chose on 2026-12-16 to enrich the starter and
showcase templates in place, in waves; the one-idea lesson templates stay
as they are. This is wave 1.

What changed:

- **Gravity degree 80** in 07, 22, 23 and 26 (was 10). With degree 10 the
  app's own Explain warned that the left-out field (~3e-05 m/s^2) is
  larger than solar pressure (ECSS-E-ST-10-04C 4.2.1b). Template 22's
  position moves about 400 m a day.
- **Flight hardware** in 07, 23 and 26, and in the four spacecraft presets
  (TD-W1-1). They carry datasheet values: a star tracker (ASTRO APS,
  8 arcsec), a gyro (ARIETIS-NS), six SS200 sun sensors and an MM200
  magnetometer. Four VRW-D-6 wheels sit in a pyramid. Navigation errors
  let the flight software see the sensors' errors. Templates
  27 and 33 to 36 keep the earlier bus (`detailed=False`) and do not
  change.
- **Earth's albedo** on in 07, 23 and 26.
- **Power** (TD-W1-2): 07's bus load 12 W becomes 35 W, its battery 80 Wh
  becomes 150 Wh, its array 0.3 m^2; 19's battery 40 Wh becomes 150 Wh,
  its bus 35 W.
- **26** keeps Berlin as its only station (TD-W1-3), so its data-loss
  lesson holds.

Outputs affected, before and after (golden spans):

| Template, output | Before | After |
|---|---|---|
| 07 `battery_charge` last / min / max [Wh] | 80 / 64 / 80 | 148.76 / 120 / 150 |
| 07 `rw_speeds` wheel 0 min [rad/s] | -27.37 (3 wheels) | -25.79 (4 wheels) |
| 07 `position_N` last x, y, z [m] (0.05 d) | 869710.0091, -323541.2144, -6859084.2175 | 869714.0756, -323547.5437, -6859078.7212 |
| 19 `battery_charge` last / min / max [Wh] | 37.835 / 35.34 / 40 | 140.519 / 129.61 / 150 |
| 22 `position_N` last x, y, z [m] (0.25 d) | 764545.6383, -882396.7708, -6822934.5122 | 764513.4345, -882525.0827, -6822927.8039 |
| 23 `rw_speeds` wheel 0 min [rad/s] | -27.43 (3 wheels) | -25.04 (4 wheels) |
| 23 `position_N` last x, y, z [m] | 523244.5224, -2008733.3679, -6604236.1006 | 523240.6434, -2008781.6779, -6604220.5551 |
| 26 `position_N` last x, y, z [m] (0.25 d) | 764545.3197, -882398.216, -6822934.2161 | 764513.1185, -882526.5216, -6822927.5097 |
| 26 `rw_speeds` wheel 0 min [rad/s] | -58.28 (3 wheels) | -1.64 (4 wheels) |

Template 19's orbit and passes, 23's battery (minimum 265.07 Wh) and 26's
data loss over the golden span (0) do not change.

| File | Before | After |
|---|---|---|
| `tests/data/scenario_hashes.json`, 07 (saved text, scenario) | 219e1441733f..., 920f8b6a8c18... | 8b87e1160fff..., e696072c5cf7... |
| `tests/data/scenario_hashes.json`, 19 | e01c0f57a8eb..., bed6185e0528... | 52dbdae690e6..., b45738a2c2db... |
| `tests/data/scenario_hashes.json`, 22 | 84a5f3039903..., 0139761a503b... | ada725ecb4c0..., 18f9c8e95f81... |
| `tests/data/scenario_hashes.json`, 23 | 8d6f0c933b6b..., a687428df28a... | 027b80d2c1c3..., 7887fe47d73c... |
| `tests/data/scenario_hashes.json`, 26 | 63e878b8d967..., 2983adf01ebe... | 03ccc4fa4dac..., c43baf29f939... |

Checked: each template was run in full and its description's claims
re-measured (`tests/test_template_claims.py`). 07's wheels reach about
250 RPM. Its Sun is held within 1.23 deg after 5 min, the sun sensors'
error; 23's within 1.14 deg. 26 still loses 0.886 Gbit over two days. The
golden outputs of the five templates were rewritten
(`scripts/update_golden_outputs.py --write 07 19 22 23 26`).

## 2026-12-15: template 20 renamed (thermal review TH-11)

No computed output changes. Template 20's name and description change
(DECISIONS TF-5), and template 33's description names the new place of
its heaters (Spacecraft > microsat-1 > Thermal model > Heaters).

| File | Before | After |
|---|---|---|
| `tests/golden/20_thermal_simulation.json`, `explain.explanation.headline` | "20 - Thermal simulation: sensor heating/cooling + reaction-wheel motor heat" | "20 - Sensor and wheel-motor temperatures" |
| `tests/data/scenario_hashes.json`, 20 (saved text, scenario) | 4103028460bb..., 9e83b6043eeb... | ad541d8ee76d..., efb8f0785749... |
| `tests/data/scenario_hashes.json`, 33 (saved text, scenario) | 142cf216265f..., 09eb43c7f5c4... | 3faeece85819..., 07eb8ad92c68... |

Checked: `tests/test_scenario_hashes.py` and the golden test of template 20
pass with the new values; every other golden output of 20 is unchanged.

## 2026-12-15: every template spacecraft has a 3D model that sets its mass properties (decisions MDL-1 to MDL-3)

**Numbers change in 20 of the 47 templates.** The 41 templates that drew
their spacecraft as a 1 m cube now carry a 3D model of their own (MDL-1).
Burki chose on 2026-12-15 that the models drive the geometry, not only
the picture (MDL-2): each model applies its mass properties, and its
facets where drag or SRP is on. The parts add up to the dry mass the
template stated, so no dry mass changes, and the centre of mass stays at
the origin. The inertia now follows the model's shape: a hidden block of
internal equipment is sized and placed to keep it close to the inertia
the template stated, but deployed arrays move it. Template 23 keeps its
mass properties: its equipment list holds the mass, so its model's parts
carry none. Templates 28, 32, 33,
34, 38 and 43 had a model already and are unchanged.

Outputs affected:

- **Orbit-only templates** (01 to 05, 08, 09, 16, 18, 22, 24, 25, 29 to
  31, 37, 39, 40, 42, 45, 46): only the explainer's badge
  `<spacecraft>: 3D model, N parts`. The inertia they store changes, but
  an orbit-only run does not use it, and they keep their typed drag area
  (the model's facets are not applied there).
- **Attitude templates**: the inertia, so the default control gains
  (`default_mrp_gains_for_inertia`) and every attitude, rate, torque and
  wheel series. Template 06: inertia diagonal [92.2, 92.2, 72.0] kg m^2
  becomes [112.0, 117.3, 52.4]; K 0.3324 becomes 0.3651 and P 2.849
  becomes 3.130. Templates 07, 14, 19, 20 and 41: [20.5, 20.5, 16.0]
  becomes [19.73, 19.73, 15.4]; K 0.07389 becomes 0.07112. The largest
  change of a diagonal term is 36 % (templates 11, 12, 17, whose wings
  lower the moment about the wing axis); the smallest 3.7 % (10).
- **Lifetime areas** from the facets (total area / 4): template 07 1.0 m^2
  becomes 1.12 m^2 (it had no facets; its model has six); template 27
  5.17 m^2 becomes 4.92 m^2 (twelve typed facets become ten from the
  model). Template 23's facets go from eight to ten (its control torque
moves by up to 1.3 % of its range); 21, 26, 35 and 36
  keep eight, rebuilt from the model at the stated areas.
- **Events**: template 11 records 20 thruster firings (before: 16),
  template 17 records 6 (before: 7).
- **Monte Carlo**: template 44 disperses the inertia around a new nominal
  value, so every run's numbers change; it keeps its cannonball SRP,
  because it disperses the SRP coefficient (MDL-2).

Facets are not applied where drag and SRP are both off, so no template
gains the warning "facets are unused".
Checked with `tests/test_template_claims.py` (44 passed; template 41
first missed its 0.01 deg pointing claim with deployed wings, and now
keeps body-mounted cells as its description says), with
`tests/test_stock_models.py`, and with `scripts/update_golden_outputs.py`,
which listed every difference before writing the 44 golden files.

## 2026-12-15: the atmosphere density is stamped with its state's time (audit 2026-12 SIM-06)

**Timestamps change; no force or trajectory changes.** The atmosphere
runs before the spacecraft in the dynamics task, so at tick t it reads
the state of t − step, like the eclipse and the solar panels (restamped
on 2026-12-12). The `<sc>.atmosphere.density` series is now stamped one
step earlier (decision SIM6-1, Burki's choice of 2026-12-15). Recording
every step, it starts at 0 and ends one step before the run, so it is one
sample shorter than the other series. The drag force uses the same
density as before.
Outputs affected: the density series, which a run records only with the
3D model's surface exposure analysis on, and the atomic-oxygen flux and
fluence of that analysis, which read it. No template turns the analysis
on, so no golden file changes. Before and after, for template 28 on an
eccentric orbit (perigee 300 km, e = 0.02, 30 s step, recorded every
step): the density at t = 600 s reads 3.8713e-14 kg/m^3 (before:
4.1614e-14 kg/m^3, the value of t = 570 s); at t = 1200 s it reads
1.4941e-14 kg/m^3 (before: 1.5393e-14 kg/m^3).
Checked with `tests/test_state_timing.py`: at a 30 s step the density at
t is within 1 % of the same run's at a 2 s step (before: 9.6 % off; it
matched the 2 s run's density at t − 30 s).

## 2026-12-14: one format for every length of time shown (audit 2026-12 CQ-12)

**No number changes.** Every length of time now reads as its largest
unit and the next one down ("1 h 30 min"; decision SR-10). The golden
files change only in text: the explainer's Duration tile and the
predicted-pass notes. Before and after for template 19: Duration "2.25 h"
becomes "2 h 15 min"; "first at 10 min for 8 min" becomes "first at
10 min 30 s for 7 min 30 s". The pass times themselves are unchanged
(630 s and 450 s); the old format rounded them to whole minutes.
Outputs affected: the Duration tile and pass notes of 32 golden files.
Checked with `scripts/update_golden_outputs.py`, which listed every
difference before writing: all were these two texts.

## 2026-12-14: code structure, part 2 (audit 2026-12 CQ-04, CQ-08, CQ-10)

**No number changes.** `MainWindow`, `schema/scenario.py` and `cli.py`
are split into modules, and the two large import cycles are broken
(decisions SR-6 to SR-9); every name stays importable from its old place.
Outputs affected: none. Checked as for part 1: every template gave
bit-identical series, warnings, build journal and pipeline before and
after; the generated field help and ICD files and every command's
`--help` text are unchanged.

## 2026-12-14: the app's reproduction bundle holds every file of a run folder (audit 2026-12 CQ-05)

**No number changes.** Results › Export › Reproduction bundle writes the
run folder with the same function as `spacemissionstudio run --out-dir`
(`engine/run_folder.py`), so a bundle now also holds `pipeline.json` and,
for a Mission Sequence run the app still holds, `command_summary.csv`.
Every file the bundle wrote before is the same. The refactors of the same
pull request (decisions SR-1 to SR-5) move no number: every template gave
bit-identical series, warnings, build journal and pipeline before and
after. Outputs affected: the bundle's file list only; nothing in the
regression baseline. Checked by `tests/test_run_folder.py` and
`tests/gui/test_results_widget.py::test_a_bundle_holds_the_shown_runs_command_summary`.

## 2026-12-14: the CSV files of Export all get the commented header (audit 2026-12 HF-15, the part left open)

**No number changes.** The CSV files that Results › Plots › Export all
writes beside the images start with the same `#` lines as the CSV files
of Export CSV (2026-12-12 entry): the series and unit, `time_s` as TDB
seconds since t0 with t0 in UTC, and the frame. Rows and header are as
before; the app's readers skip `#` lines. Outputs affected: those CSV
files only; nothing in the regression baseline. Checked by
`tests/gui/test_plot_workspace.py::test_export_all_csvs_say_their_time_scale_epoch_and_frame`.

## 2026-12-13: run identity, pins and environment differences (audit 2026-12 HF-06, HF-07, HF-10, HF-05 (b))

**No number changes.** What changes is what is recorded with a run:

- Scenario files: schema version 10 adds the optional `scenario_id`; the
  47 templates change only on their `schema_version` line. As at every
  schema step, that line changes each template's saved text and
  `scenario_sha256` (`tests/data/scenario_hashes.json` is recorded again,
  94 values). The ID itself is left out of `scenario_sha256`, so a save
  that writes it changes no hash.
- `run.json` in the run store: `"scenario_path"` (the file the run ran
  from) and, for a pinned run, `"pinned": true`.
- The comparison JSON: `environment_differences` (additive).
- A run's provenance exported from the app: `scenario_matches_editor`
  (true or false). The command line and the API do not write it.
- Outputs affected: the scenario hash of every template run; nothing in
  the regression baseline (it leaves the scenario hash out). Checked with
  the full suite.

## 2026-12-12: event timing, station access and exported data (audit 2026-12 SIM-04, SIM-05, SIM-06, SIM-08, HF-15)

**Every event's start and end, Contact time and Eclipse time change;
the eclipse and power series move one step earlier; access follows the
geodetic elevation; OEMs split at burns; series CSVs gain a header.**
By the owner's decisions of 2026-12-12 (fix thread F9, decisions
"Event timing and exported data"):

- **Event edges midway between samples** (SIM-05). An event ran from its
  first to its last sample, so each duration was short by about one
  interval. Each edge is now midway between the samples either side of
  it. Template 22's first pass over Berlin (30 s recording): 630 to
  1080 s (450 s) before, 615 to 1095 s (480 s) after. Template 01 over
  Berlin (10 deg mask, one day): Contact time 930 s before and 1050 s
  after at a 30 s step, 780 s and 1020 s recording every 60 s, against
  1068 s at a 1 s step. A burn's delta-V and a downlink's data do not
  change. Results › Overview shows the edge resolution under Contact
  time and Eclipse time (a new `note` of the figures, also in the
  baseline).
- **Eclipse and power series stamped with the state they read**
  (SIM-06). `<sc>.eclipse.illumination_factor`, `<sc>.battery_net_power`
  and `<sc>.solar_array.<array>.power` move one dynamics step earlier and
  end one step before the run. Eclipse events move with them: template
  08's first eclipse, 1300 to 3440 s before, is 1285 to 3435 s after
  (one 10 s step earlier, then the midpoints). At a 10 s step against a
  1 s run, the penumbra sunlight of template 06 differed by up to 0.45
  before and 8e-5 after. Forces, SRP, the battery charge and every other
  series are unchanged.
- **Access from the geodetic elevation** (SIM-08). `has_access` was
  Basilisk's test on the geocentric elevation, up to 0.19 deg off the
  plotted geodetic one. Now it is set from the geodetic elevation. Over
  Berlin (template 01, one day) 2 of 2,881 samples change. A Mission
  Sequence's `pass_start` and `pass_end` fire on the geodetic edge:
  template 23's report at the pass start moves from 622 s to 624 s, and
  everything after it in that template moves too. The link budget's
  inputs (slant range, elevation) are unchanged.
- **OEM segments at impulsive burns** (SIM-04). A run with a Mission
  Sequence `maneuver` or `lambert_transfer` records the series
  `<sc>.impulsive_burn.position_at_burn_N`, `velocity_before_burn_N` and
  `delta_v_N` (templates 08 and 16 gain them), and
  its OEM has one segment per coast arc. Template 08 (one 50 m/s burn):
  the leave-one-out interpolation error next to the burn was 143 m and
  is now under 0.1 m.
- **CSV header** (HF-15). Each series CSV of a run with provenance
  starts with `#` lines: the series and unit, `time_s` as TDB seconds
  since t0 with t0 in UTC, and the frame. The plots say EME2000 instead
  of ECI. No number changes.
- Checked by `tests/test_events.py`, `tests/test_run_summary.py`,
  `tests/test_state_timing.py`, `tests/test_geodesy.py::test_station_access_follows_the_geodetic_elevation_that_is_plotted`,
  `tests/test_ccsds_odm.py` (the OEM tests) and `tests/test_results.py`;
  the regression baseline is rewritten for all 47 templates.

## 2026-12-12: angles, frames and the LTAN helper (audit 2026-12 HF-09, SIM-03, SIM-12; fix thread F8)

**Mean elements: the angle range only (HF-09, owner decision).**
`engine.service._mean_elements` now wraps the mean RAAN, argument of
periapsis and true anomaly to [0, 2 pi), as the osculating elements;
`clMeanOscMap` returned them unwrapped. No orbit changes.

- Outputs affected: `{spacecraft}.orbit_elements_mean.raan`,
  `.arg_periapsis` and `.true_anomaly` (series, CSV, reports of a Mission
  Sequence, the mean-element point traces).
- Before and after: template 22, mean RAAN −100.6° → 259.4° (osculating
  259.4°); template 23, the report value
  `smallsat-1.orbit_elements_mean.arg_periapsis` 15.693 rad → 3.127 rad
  (15.693 − 4 pi).
- Checked: `tests/test_osculating_elements.py::test_mean_element_angles_are_in_the_osculating_range`
  (failed before). The golden baseline compares wrapping angles modulo
  2 pi, so only the Mission Sequence report values of templates 08 and 23
  differed; `scripts/update_golden_outputs.py --write` rewrote the stored
  mean-angle numbers of 34 of the 47 files.

**The LTAN helper (SIM-03, owner decision).**
`engine.orbit_design.raan_for_ltan_deg` uses the mean Sun's right
ascension in J2000 instead of the true Sun's of date. It writes the RAAN
field only when the user presses **Compute RAAN for LTAN...**; no saved
file changes, and the bundled templates keep their RAAN values (frozen
in `scripts/_generate_templates.py`).

- Before and after: 2030-01-01T00:00 UTC, 10:30 LTAN: 259.03° → 257.81°;
  2030-11-03T00:00 UTC, 10:30: 195.69° → 199.40°.
- Checked: against SPICE, the J2000 right ascension of ITRF93's
  Greenwich meridian at 12:00 UTC on three dates in 2026, within 0.001°
  (`tests/test_orbit_design.py`; the old helper was 3.9° off on
  2026-02-11).

**The ground map and the 3D View (SIM-12, display only).**
`engine.scene3d` turns J2000 into the run's Earth-fixed frame
(`operations.geometry.earth_dcm`) instead of by the Earth rotation angle
about J2000's z, and takes the Sun from ERFA. No result file changes.

- Before and after: 2026-02-11T00:00 UTC, r_N = (4000, 3000, 5000) km:
  latitude 45.0000° → 45.1180°, longitude −103.8679° → −103.7815°
  (SPICE ITRF93: 45.1179°, −103.7818°).
- Checked: `tests/test_scene3d.py::test_the_ground_track_and_the_sun_are_in_the_runs_earth_fixed_frame`.

## 2026-12-12: the recording interval in the provenance (audit 2026-12 SIM-10, PR #434)

**No number changes. The run's provenance gains two entries.** By the
owner's decision of 2026-12-12, the provenance records 'Record every' as
asked (`record_interval_s`) and as done (`effective_record_interval_s`).
Basilisk records on dynamics steps only, so it rounds the interval up to
whole steps: 45 s at a 30 s step records every 60 s.

- Outputs affected: `provenance.json` of every run and export, and the
  provenance part of the regression baseline (`/run/provenance/...`: two
  new keys, no value changed). A record from before has neither (None).
- Not affected: every series, summary and event of every template.
- Checked by `tests/test_validation_integrators.py::test_the_provenance_records_the_interval_asked_and_used`
  and the baseline's comparison (only the two new keys).

## 2026-12-11: the Run length of a run that stopped at its start (audit 2026-12 HF-01)

**Only a run whose series have no sample changes: its Run length is now
0 h instead of missing.** `engine.run_summary.summarize` dropped the Run
length figure when no series had a sample, so Results › Overview showed
zeros (passes, contact, eclipses) with no Run length, and they read as a
result. A run that re-entered at t = 0 is such a run. The figure is now
0 h, with "no series recorded a sample" as its source.

- Outputs affected: the Run length card of Results › Overview, the
  summary of Compare, and a Monte Carlo case's `run_length` outcome, only
  for such a run (before: absent; after: 0.0 h).
- Not affected: every run that recorded a sample, so every template and
  the regression baseline (`tests/test_golden_outputs.py`) are unchanged.
- Checked by `tests/gui/test_run_state.py::test_the_run_length_is_never_missing_and_says_when_a_run_stopped_early`.

## 2026-12-07: NASA MSFC's December 2026 prediction (SRelD K-55, decision SW-1)

**Drag after CelesTrak's daily forecast changes: lifetimes most, runs
in 2030 slightly. Template 45's description and its two scenario hashes
change, and so do template 37's.** By the owner's decision of 2026-12-07, the bundled
solar-cycle prediction is now NASA MSFC's December 2026 issue
(`dec2026f10-prd.txt`). It replaces the November 2026 issue. Drag uses
the prediction only after the end of CelesTrak's daily forecast
(2027-01-19 in the bundled file). Thus these outputs change:

- the lifetime over a year, which always goes into 2027 or later;
- the runs of the templates that start in 2030 (they warn "space
  weather uses MSFC's prediction");
- the note that names the file, in the warnings and in the disposal
  notes of the budget.

The December table starts in June 2026 (November's started in May) and
ends in October 2041, as before. It differs from November's from June
2026 to November 2031. In those months it is a little lower in most
months (the 50th-percentile F10.7 is lower in 48 months from 2027 and
higher in none; the 50th-percentile Ap is lower in 57 and higher in
none). Thus the orbits decay a little more slowly. From December 2031
the two tables are the same. In the runs, the mean semi-major axis
moves by 0.33 m at most over the regression span. The attitude,
actuator, thermal and operations outputs that respond to drag move by
small amounts.

| Month | November 2026 issue | December 2026 issue |
|---|---|---|
| June 2027, 50th percentile, F10.7 | 104.3 sfu | 103.9 sfu |
| January 2030, 50th percentile, F10.7 / Ap | 74.1 sfu / 11.3 | 74.0 sfu / 10.8 |
| January 2030, 95th percentile, F10.7 / Ap | 78.7 sfu / 15.9 | 78.7 sfu / 15.5 |

| Template, spacecraft, drag coefficient | Output | Before | After |
|---|---|---|---|
| 18 LEO station keeping, leo-sat-1, its own | lifetime | 28307905.3 s (327.6 days) | 28600238.2 s (331.0 days) |
| 18 LEO station keeping, leo-sat-1, Cd 2.2 | perigee after a year | 319.760 km | 321.686 km |
| 44 Monte Carlo attitude, sat-1, Cd 2.2 | lifetime | 26914547.0 s (311.5 days) | 27138691.1 s (314.1 days) |
| 44 Monte Carlo attitude, sat-1, its own | lifetime | 19854714.0 s (229.8 days) | 20067441.9 s (232.3 days) |
| 25 Monte Carlo orbit and drag, sat-1, its own | perigee after a year | 359.864 km | 360.326 km |
| 21 disturbance torques, rods-off, its own | perigee after a year | 416.030 km | 416.408 km |
| 08 mission sequence orbit raise, sat-1, its own | perigee after a year | 378.598 km | 378.714 km |
| 22 starter first LEO satellite, my-sat, Cd 2.2 | perigee after a year | 536.416 km | 536.428 km |
| 04 Walker constellation, leo-01-01, Cd 2.2 | perigee after a year | 688.559 km | 688.560 km |
| 18 LEO station keeping, leo-sat-1 | run: mean semi-major axis change | 5599.596 m | 5599.926 m |
| 21 disturbance torques, rods-off | run: mean semi-major axis change | -10.321 m | -10.169 m |
| 25 Monte Carlo orbit and drag, sat-1 | run: mean semi-major axis change | -3.811 m | -3.662 m |
| 45 solar activity past 104 days, sat-1 (95th) | run: mean semi-major axis change | -17.136 m | -17.042 m |
| 05 formation flying phasing, chief-1 | run: mean semi-major axis change | -0.373 m | -0.368 m |
| 22 starter first LEO satellite, my-sat | run: mean semi-major axis change | 4.763 m | 4.774 m |
| 29 ROE formation helix, chief-1 | run: mean semi-major axis change | -1.435 m | -1.422 m |
| 44 Monte Carlo attitude, sat-1 | batch: 1-sigma at the end, along-track / radial | 0.791 m / 0.731 m | 0.783 m / 0.722 m |

Outside the regression baseline:

| Case | Output | Before | After |
|---|---|---|---|
| `spacemissionstudio lifetime` on template 22 | re-entry | 2047-04-08, 17.26 years | 2047-04-09, 17.27 years |
| `examples/altitude_lifetime_sweep.py`, 400 km | lifetime | 2.66 years | 2.67 years |
| Template 45, 110 days, 95th / 50th / 5th percentile | mean semi-major axis change | -9.20 / -7.49 / -6.05 km | -9.19 / -7.38 / -6.05 km |
| Template 37, the batch of 30 runs (seed 37) | R-DECAY-01: runs that lose more than 19 m; estimate; bound | 2; 0.067; 0.168 | 1; 0.033; 0.124 |
| ROE hold, template 05's follower with three times the chief's drag area, 3 days, compensated | largest along-track error after half a day; burns; delta-V | 20.18 m; 36; 0.0377 m/s | 20.09 m; 30; 0.0375 m/s |
| same, not compensated | largest along-track error after half a day; burns; delta-V | 26.77 m; 60; 0.0436 m/s | 26.67 m; 57; 0.0438 m/s |

The ROE hold is the case of `tests/test_roe_formation_run.py`; its
assertions do not change, only the measured values its docstring gives.
The User Manual's table (`docs/user-manual/roe-formation.md`) and the
one in `USER_MANUAL.md` have the new values. The table in
`USER_MANUAL.md` still gave October's values (within 13 m, 30 burns,
0.036 m/s); it now gives December's.

Template 45's description named "NASA MSFC's prediction of November
2026" and gave a fall of "about 7.5 km" at the 50th percentile. It now
names December 2026 and "about 7.4 km". The other numbers of the
description stay true (about 9.2 km, about 6.0 km, Ap about 15).
Template 37's description said that 2 of 30 runs lose more than 19 m
(estimate 0.067, bound 0.17). With the new file 1 run does (estimate
0.033, bound 0.12); R-ALT-01, the lowest altitude and the sensitivities
do not change. Its description and `test_37_...` in
`tests/test_template_claims.py` now give these values. Thus the two
hashes of each of the two templates in `tests/data/scenario_hashes.json`
change. Their golden files hold neither hash.

| Template | Hash | Before | After |
|---|---|---|---|
| 45 | `saved_text_sha256` | `207132dc02f3aca5e6024edd50ce40274438b5eab24d4a557b5482b07c72e566` | `74ffee7a62961ac6e2b5d08aff00631d56f8614730d3c7bb315176753da3a973` |
| 45 | `scenario_sha256` | `2237be8af139cb7db5bd944ec20feed8fb97ccf8aeeafc934ee95bac18f1cf41` | `22309a1595adf8300a4638f293eb1e809dca0941fc71d5c53b9c548066253616` |
| 37 | `saved_text_sha256` | `366d89316ec88181f889fd32a1307e892b053a663292424b50f230ecd2933004` | `146ac838699f388d8a735baef7f3432c2e605acb50b11bec5e45db0781eed93b` |
| 37 | `scenario_sha256` | `48200bb3345a5a9e069cd02e67dd3976f58166d15a0c4c125c51518952dd122c` | `3791c5a72b90bba382f75cd96f21c381376a1179ed0b3393228ea918a8f60cf3` |

Twenty-seven golden files change. The lifetimes move in 25 templates
(04, 05, 07, 08, 18, 21 to 29, 32 to 38, 40 and 43 to 45), and so do
their runs, as above. Templates 03 and 46 change only in the file name
of a disposal note. Nineteen templates compare equal (01, 02, 06, 09 to
17, 19, 20, 30, 39, 41, 42 and 47): they compute no lifetime with drag,
and their runs do not reach the prediction. Template 31 was not run
here, because the Eros shape model is not installed in this container.
It flies around Eros with drag off and computes no lifetime, so the
prediction cannot reach it.

Checked: `python scripts/update_golden_outputs.py` compared all the
templates first. Then `--write` rewrote only the 27 that differ, and
gave the same counts of differences. Every difference was read with a
script that compares the old and new files leaf by leaf: the lifetimes,
the runs above, the batch spreads, the file name, nothing else.
`tests/test_spaceweather.py` and `tests/test_template_claims.py` read
the new values from the bundled file.
## 2026-12-07: Scenario schema version 9 (decisions MC-42 and MC-43)

**No computed number changes. The scenario hashes of the templates
change.** The scenario file is now at schema version 9. Version 9 adds
the Monte Carlo dispersions `burn_magnitude_error` and
`burn_direction_error`. They are the execution errors of a spacecraft's
burns in the Mission Sequence (Monte Carlo plan item C1,
`docs/developer/monte-carlo-plan.md` §6.2). The migration from 8 to 9
sets the version and changes nothing else, as the steps to 6, 7 and 8
did.

The 47 templates are saved at version 9. In each template file, only the
line `"schema_version": 8` changed to `"schema_version": 9`. No template
has a burn error. The version is part of the saved text and of the
scenario's canonical JSON, so both hashes of each template in
`tests/data/scenario_hashes.json` change (94 values). The file was
recorded again with the computation of `tests/test_scenario_hashes.py`.

Templates 37 and 45 also have the new description text of the entry
above (NASA MSFC's December 2026 prediction). Their version 9 hashes
are those of that text: 37 `75d8bed42d9e...` (saved text) and
`967d91754806...` (scenario), 45 `048020c034d4...` and
`a34a073578e9...`. The file was recorded again after the merge of
`develop` into `feat/mc-phase-c`.

| Template | Hash | Before (version 8) | After (version 9) |
|---|---|---|---|
| 01 two-body circular orbit | saved text SHA-256 | `e9a45e2bec35...` | `c9a6fda81376...` |
| 01 two-body circular orbit | scenario SHA-256 | `6dd3aa840c2a...` | `e6a662218e13...` |
| 44 Monte Carlo attitude, inertia, rate, SRP and density | saved text SHA-256 | `827106ec87dc...` | `344a95b799a5...` |
| 44 Monte Carlo attitude, inertia, rate, SRP and density | scenario SHA-256 | `14d3b857590b...` | `be74ccdd94c0...` |

How it was checked: for each of the 47 templates, the version was set
back to 8 in the saved text at version 9. The text then gives the
recorded version 8 hash, and so does the canonical JSON. So the version
is the only difference. The golden output files (`tests/golden/`) do not
change. They hold no schema version. A run or a batch without a burn
error flies its burns as before (`scripts/update_golden_outputs.py`
reports no difference).

A file saved at version 9 does not open in SpaceMissionStudio 2.21.0 or
earlier. Every older file still opens.

## 2026-12-02: the sun-sensor copies draw their sensors' noise; template 43's note (decisions SF-5 and SAF-7)

**Results change only for a scenario that uses the Sun-heading estimate
with noisy sun sensors. No template does, so no golden file changes.
The scenario hashes of template 43 change.**

The flight software's copies of the sun sensors
(`fsw_params.use_css_estimation`) kept Basilisk's default seed unless
the sensor had a fault (SF-1, SF-2): no task holds them, so
`seeds.assign_rng_seeds` did not reach them. Every noisy copy drew the
same noise, and none drew the noise of its sensor's reading (audit E5).
Now each copy has its sensor's seed (decision SF-5).

Affected outputs, for such a scenario:
`<spacecraft>.sun_heading_body_estimated` and the attitude it steers.
The sensors' own readings do not change.

| Case | Output | Before | After |
|---|---|---|---|
| Template 14 for 0.005 day, css-1 and css-2 with `noise_std` 0.05 | final `sun_heading_body_estimated` | [0.028048330976108794, 0.029070690552563824, 0.9991837599161887] | [-0.05666012491591252, -0.020578231776128855, 0.9981814297117939] |
| same | final `attitude_sigma_BN` | [0.4238782400217739, 0.37391032006023767, -0.18975457648298383] | [0.4224163863676042, 0.3757004723060983, -0.1882628087261542] |

Template 43's description said to give the mesh's full path after
Save As in another folder; Save As copies the mesh (SAF-3), and the
note now says so (decision SAF-7, the owner's choice of 2026-12-01).
The description is part of the saved text and of the scenario's
canonical JSON, so both of its hashes in
`tests/data/scenario_hashes.json` change (2 values). Its golden file
holds neither hash and does not change.

| Template | Hash | Before | After |
|---|---|---|---|
| 43 3D model | saved text SHA-256 | `386d584c7531...` | `64ec75e2a648...` |
| 43 3D model | scenario SHA-256 | `f98f0dc84d91...` | `c9dbaf681974...` |

How it was checked: the full test suite with the golden comparison of
every template; the templates were searched for `use_css_estimation`
(only template 14, whose sun sensors have no noise).
`tests/test_sensor_faults_in_fsw.py::test_noisy_copies_without_a_fault_each_draw_their_sensors_noise`
fails without the change: both copies had the seed 464374481, and
neither read its sensor's values. With the change, each copy reads its
sensor's values sample by sample.

## 2026-11-30: sensor faults reach the flight software (decisions SF-1 to SF-4)

**Results change only for a scenario with a fault in the loop. No
template has one, so no golden file changes. The scenario hashes of
template 47 change.** A sun sensor's or a magnetometer's `fault_mode`
changed its reading only (TPL-B5). The owner decided on 2026-11-30 that
faults shall reach the flight software. Now the copies of the sensors
that the flight software reads take the sensor's fault and its seed:
the sun sensors of the Sun-heading estimate
(`fsw_params.use_css_estimation`) and the magnetometer of the torque
rods' momentum management (`magnetic_momentum_management`).

Affected outputs, for a scenario with a fault in the loop:
`<spacecraft>.sun_heading_body_estimated` and the attitude it steers;
`<spacecraft>.mtb_dipole_commanded`, the wheel speeds and the attitude.
The sensors' own readings do not change.

| Case (`tests/test_sensor_faults_in_fsw.py`) | Output | Before | After |
|---|---|---|---|
| Template 14 for 0.005 day, css-1 `stuck_max` | largest angle between the estimated Sun heading with and without the fault | 0 deg | 32.40674173173475 deg |
| same | final `attitude_sigma_BN` | [0.4242072273839339, 0.37342580799309444, -0.18848806451076416] | [0.29765064964728577, 0.421032239600114, -0.11547656925695235] |
| Template 13 for 0.01 day, a magnetometer mag-1 with x `stuck_value` 0 T | final `mtb_dipole_commanded` [A*m^2] | [6.106079113684583, 2.405497300278305, 9.32803129376229, 6.018593390801245] | [7.929103469111448, 0.09017497104674019, 1.169385247841622, 5.670486155743679] |
| same | final `rw_speeds` [rad/s] | [79.1546547215868, 25.964814318257712, 61.784472111203414, 34.814084075218545] | [78.71232064008441, 25.268533841766356, 57.96332959674745, 39.929147427775675] |

"Before" is the run without the fault, which is what the flight
software read before this change.

Template 47 has three faults, but its flight software reads the true
state and it has no torque rods. Its golden file does not change. Its
description's note said that the copies have no faults; the new note
is part of the saved text and of the scenario's canonical JSON, so both
of its hashes in `tests/data/scenario_hashes.json` change (2 values).

| Template | Hash | Before | After |
|---|---|---|---|
| 47 sensor faults | saved text SHA-256 | `ad504c31e373...` | `db2bde87128c...` |
| 47 sensor faults | scenario SHA-256 | `9791f5210932...` | `f9bb33406ca6...` |

How it was checked: the full test suite with the golden comparison of
every template; each template's sensors were searched for a
`fault_mode` other than "none" (only template 47 has one, without
`use_css_estimation` or torque rods). `tests/test_sensor_faults_in_fsw.py`
fails without the change: the estimate and the dipoles stayed as
without the fault, and the copies kept their own seeds. With the
change, the copy of a sun sensor with a `random` fault reads the same
values as the sensor, sample by sample.

## 2026-11-30: Budgets section version 3 (decisions PE-22 to PE-26)

**No computed number changes. The scenario hashes of template 38
change.** A spacecraft's `budgets` section is now at its own version 3.
Version 3 adds the optional `pointing.attitude_fix_interval_s`, the time
between attitude fixes (PE-21). The migration from 2 to 3 sets the
version and changes nothing else, as the step from 1 to 2 did.

Template 38 is the only template with a budgets section. It is saved at
section version 3: in its file, only the line `"version": 2` of the
budgets section changed to `"version": 3`. The template has no time
between attitude fixes and no gyroscope contributor. The version is part
of the saved text and of the scenario's canonical JSON, so both of its
hashes in `tests/data/scenario_hashes.json` change (2 values).

| Template | Hash | Before (section version 2) | After (section version 3) |
|---|---|---|---|
| 38 budgets | saved text SHA-256 | `ad33a05e6ab8...` | `a4ba12edc05b...` |
| 38 budgets | scenario SHA-256 | `a77b619e29d3...` | `8872ad77f7fb...` |

How it was checked: the saved text at version 3 with the section version
set back to 2 gives the recorded version 2 hash, and so does the
canonical JSON. So the version is the only difference. The golden output
file of template 38 (`tests/golden/`) does not change: it holds no
section version, and the run does not read the pointing budget.

A file with a version 3 budgets section does not open in
SpaceMissionStudio 2.17.0 or earlier. Every older file still opens.

## 2026-11-24: Scenario schema version 8 (decisions MC-37 and MC-38)

**No computed number changes. The scenario hashes of the templates
change.** The scenario file is now at schema version 8. Version 8 adds
the Monte Carlo dispersion `density_scale`, a scale on the atmospheric
density that drag reads, with an empty `spacecraft` (Monte Carlo plan
item C1, `docs/developer/monte-carlo-plan.md` §6.1). The migration from
7 to 8 sets the version and changes nothing else, as the steps to 6 and
7 did.

The 37 templates are saved at version 8. In each template file, only the
line `"schema_version": 7` changed to `"schema_version": 8`. No template
has a density scale. The version is part of the saved text and of the
scenario's canonical JSON, so both hashes of each template in
`tests/data/scenario_hashes.json` change (74 values). The file was
recorded again with the computation of `tests/test_scenario_hashes.py`.

| Template | Hash | Before (version 7) | After (version 8) |
|---|---|---|---|
| 01 two-body circular orbit | saved text SHA-256 | `2e5451d7e2df...` | `e9a45e2bec35...` |
| 01 two-body circular orbit | scenario SHA-256 | `7011c393d4db...` | `6dd3aa840c2a...` |
| 37 Monte Carlo requirements and sensitivity | saved text SHA-256 | `66ea1b8210c6...` | `366d89316ec8...` |
| 37 Monte Carlo requirements and sensitivity | scenario SHA-256 | `6b2664e68eed...` | `48200bb3345a...` |

How it was checked: for each of the 37 templates, the saved text at
version 8 with the version set back to 7 gives the recorded version 7
hash, and so does the canonical JSON. So the version is the only
difference. The 37 golden output files (`tests/golden/`) do not change:
they hold no schema version, a run records no migration for a template,
and a batch without a density scale builds its runs as before (the
Monte Carlo golden outputs of templates 09, 25 and 37 are
byte-identical).

A file saved at version 8 does not open in SpaceMissionStudio 2.15.0 or
earlier. Every older file still opens.

## 2026-11-23: Scenario schema version 7 (decisions MC-20 and MC-22)

**No computed number changes. The scenario hashes of the templates
change.** The scenario file is now at schema version 7. Version 7 adds
the optional Monte Carlo batch seed (`monte_carlo.seed`, Monte Carlo
plan item B1) and the optional confidence of a spacecraft's thermal
Monte Carlo (`thermal.monte_carlo.confidence`, item B4,
`docs/developer/monte-carlo-plan.md`). The migration from 6 to 7 sets
the version and changes nothing else, as the steps to 5 and 6 did.

The 36 templates are saved at version 7. In each template file, only the
line `"schema_version": 6` changed to `"schema_version": 7`. No template
has a batch seed or a thermal confidence, and neither is written when it
is empty, so nothing else in the saved text changes. The version is part
of the saved text and of the scenario's canonical JSON, so both hashes
of each template in `tests/data/scenario_hashes.json` change (72
values). The file was recorded again with the computation of
`tests/test_scenario_hashes.py`.

| Template | Hash | Before (version 6) | After (version 7) |
|---|---|---|---|
| 01 two-body circular orbit | saved text SHA-256 | `5fe0c12ed95b...` | `2e5451d7e2df...` |
| 01 two-body circular orbit | scenario SHA-256 | `87df88c83426...` | `7011c393d4db...` |
| 25 Monte Carlo orbit and drag dispersions | saved text SHA-256 | `ee22d35d892d...` | `1eadc7b75e51...` |
| 25 Monte Carlo orbit and drag dispersions | scenario SHA-256 | `143c05791586...` | `fc8d17a68e69...` |

How it was checked: for each template, the saved text at version 7 with
the version set back to 6 gives the recorded version 6 hash, and so does
the canonical JSON. So the version is the only difference. The 36 golden
output files (`tests/golden/`) do not change: they hold no schema
version, a run records no migration for a template, and a batch without
a seed draws what it drew before (the Monte Carlo golden outputs of
templates 09 and 25, `final_spread`, `run_table`'s default columns and
`summary_lines`, are byte-identical).

A file saved at version 7 does not open in SpaceMissionStudio 2.14.2 or
earlier. Every older file still opens.

## 2026-11-21: Scenario schema version 6 (decision MC-4)

**No computed number changes. The scenario hashes of the templates
change.** The scenario file is now at schema version 6. Version 6 adds
the optional Monte Carlo `requirements` list (`monte_carlo.requirements`,
Monte Carlo plan item A2, `docs/developer/monte-carlo-plan.md`). The
migration from 5 to 6 sets the version and changes nothing else, as the
step to 5 did.

The 36 templates are saved at version 6. In each template file, only the
line `"schema_version": 5` changed to `"schema_version": 6`. No template
has a requirement, and an empty list is not written, so nothing else in
the saved text changes. The version is part of the saved text and of the
scenario's canonical JSON, so both hashes of each template in
`tests/data/scenario_hashes.json` change (72 values). The file was
recorded again with the computation of `tests/test_scenario_hashes.py`.

| Template | Hash | Before (version 5) | After (version 6) |
|---|---|---|---|
| 01 two-body circular orbit | saved text SHA-256 | `3340d296834e...` | `5fe0c12ed95b...` |
| 01 two-body circular orbit | scenario SHA-256 | `d6ade2eba583...` | `87df88c83426...` |
| 25 Monte Carlo orbit and drag dispersions | saved text SHA-256 | `b662eb6872c2...` | `ee22d35d892d...` |
| 25 Monte Carlo orbit and drag dispersions | scenario SHA-256 | `62f3bf244d08...` | `143c05791586...` |

How it was checked: for each template, the saved text at version 6 with
the version set back to 5 gives the recorded version 5 hash, and so does
the canonical JSON. So the version is the only difference. The 36 golden
output files (`tests/golden/`) do not change: they hold no schema
version, a run records no migration for a template, and the Monte Carlo
golden outputs (`final_spread`, `run_table`'s default columns,
`summary_lines` of templates 09 and 25) are byte-identical.

A file saved at version 6 does not open in SpaceMissionStudio 2.13.1 or
earlier. Every older file still opens.

## 2026-11-17: Scenario schema version 5 (decision B-01)

**No computed number changes. The scenario hashes of the templates
change.** The scenario file is now at schema version 5. Version 5 adds
the optional `budgets` section of a spacecraft (the equipment list, the
system modes and the static power budget; `docs/developer/system-budget-phase1-design.md`).
The migration from 4 to 5 sets the version and changes nothing else.

The 36 templates are saved at version 5. In each template file, only the
line `"schema_version": 4` changed to `"schema_version": 5`. The version
is part of the saved text and of the scenario's canonical JSON, so both
hashes of each template in `tests/data/scenario_hashes.json` change (72
values). The file was recorded again with the computation of
`tests/test_scenario_hashes.py`.

| Template | Hash | Before (version 4) | After (version 5) |
|---|---|---|---|
| 01 two-body circular orbit | saved text SHA-256 | `0227e9b704fb...` | `3340d296834e...` |
| 01 two-body circular orbit | scenario SHA-256 | `16f53b9bde04...` | `d6ade2eba583...` |

How it was checked: for each template, the saved text at version 5 with
the version set back to 4 gives the recorded version 4 hash, and so does
the canonical JSON. So the version is the only difference. The 36 golden
output files (`tests/golden/`) do not change: they hold no schema
version, and a run records no migration for a template.

A file saved at version 5 does not open in SpaceMissionStudio 2.10.0 or
earlier. Every older file still opens.

## 2026-11-16: NASA MSFC's November 2026 prediction (SRelD K-33)

**Drag beyond CelesTrak's daily forecast changes: lifetimes most, some
runs slightly.** By the owner's decision of 2026-11-16, the bundled
solar-cycle prediction is now NASA MSFC's November 2026 issue
(`nov2026f10-prd.txt`) instead of October's. Drag uses it only past the
end of CelesTrak's daily forecast (2026-12-29 in the bundled file). So it
changes the lifetime over a year, which always reaches into 2027; the runs
of the templates whose epoch is already past the forecast (they warn
"space weather uses MSFC's prediction"); and the note naming the file in
the warnings and in the budget's disposal notes. November's table is a
little lower than October's in most months, so the orbits decay a little
more slowly. In the runs the change is millimetres of semi-major axis over
the regression span, and the attitude and actuator series that respond
to drag move by a few parts per million of their range.

The formation test that flies template 05's follower with three times the
chief's drag area for 3 days (`tests/test_roe_formation_run.py`) also
changes. With the compensation of differential drag, its along-track
error now reaches the 20 m tolerance three times after the first half
day (largest 20.18 m, then the burn takes it back), where it peaked at
13.0 m before; 36 burns and 0.0377 m/s instead of 30 and 0.0363 m/s.
Without the compensation it reaches 26.8 m with 60 burns, as before. The
dead band fires when the error crosses the tolerance, so a hold can always
overshoot it by the drift until the burn; the test claimed 13 m it does
not guarantee. It now allows 1 m of overshoot and still requires the
uncompensated hold to exceed that. The User Manual's table
(`docs/user-manual/roe-formation.md`) has the new numbers.

| Month (50th percentile) | October 2026 issue | November 2026 issue |
|---|---|---|
| June 2027, F10.7 | 105.1 sfu | 104.3 sfu |
| January 2030, F10.7 / Ap | 74.2 sfu / 11.5 | 74.1 sfu / 11.3 |
| January 2030, 95th percentile, F10.7 / Ap | 78.7 sfu / 16.2 | 78.7 sfu / 15.9 |

| Template, spacecraft, drag coefficient | Output | Before | After |
|---|---|---|---|
| 18 LEO station keeping, leo-sat-1, its own | lifetime | 28131146.0 s (325.6 days) | 28307905.3 s (327.6 days) |
| 18 LEO station keeping, leo-sat-1, its own | last perigee | 116.107 km | 118.985 km |
| 18 LEO station keeping, leo-sat-1, Cd 2.2 | perigee after a year | 318.559 km | 319.760 km |
| 25 Monte Carlo orbit and drag, sat-1, its own | perigee after a year | 359.586 km | 359.864 km |
| 21 disturbance torques, rods-off, its own | perigee after a year | 415.803 km | 416.030 km |
| 08 mission sequence orbit raise, sat-1, its own | perigee after a year | 378.528 km | 378.598 km |
| 22 starter first LEO satellite, my-sat, Cd 2.2 | perigee after a year | 536.408 km | 536.416 km |
| 04 Walker constellation, leo-01-01, Cd 2.2 | perigee after a year | 688.558 km | 688.559 km |
| 05 formation flying phasing, chief-1 | run: mean semi-major axis change | -0.376 m | -0.373 m |
| 22 starter first LEO satellite, my-sat | run: mean semi-major axis change | 4.756 m | 4.763 m |
| 29 ROE formation helix, chief-1 | run: mean semi-major axis change | -1.443 m | -1.435 m |

Sixteen templates' lifetimes move (03, 04, 05, 07, 08, 18, 21 to 29 and
32; template 03 only in a note's file name); the runs of 05, 08, 18, 21,
22 and 23 to 29 and 32 move as above. The other 16 templates compute no
lifetime (no drag) and their runs do not reach the prediction. Checked:
the regression baseline of the 16 templates was rewritten and every
difference beyond the comparison's tolerance was read (the lifetimes, the
runs above, the file name); `tests/test_spaceweather.py` reads the new
values from the bundled file.

## 2026-11-03: `reproduce` compares a vector's components against the vector (Phase 10)

**No computed number changes; one verdict of `reproduce` does.** The
definition of done's check, a bundle made on another computer reproduced
here, found it: `reproduce` judged each column against its own largest
value, so a component that is all but zero, the z of an equatorial orbit
(at most 1.07e-10 m), failed on its rounding noise. Each value column is
now judged against its series' scale, the largest magnitude of its value
columns (the time column against its own).

| Bundle (tests/data/bundles/linux_two_body), reproduced in the test suite | Before | After |
|---|---|---|
| `sat-1.position_N [z_m]`, its difference (1.85e-12 m) as a fraction of the scale | 0.0174 (of 1.07e-10 m, the column's largest): NOT REPRODUCED | 2.7e-19 (of 6.78e6 m, the series'): reproduced |
| `sat-1.velocity_N [z_m/s]`, its difference (3.71e-15 m/s) | 0.018 (of 2.06e-13 m/s): NOT REPRODUCED | 4.8e-19 (of 7.67e3 m/s): reproduced |
| The verdict | NOT REPRODUCED: 2 of 10 series | REPRODUCED: 10 series within 1e-06 |

A real difference is still caught: the test that changes a value by 1e-4
of the position still fails the bundle. The regression baseline of all
31 templates is unchanged (`reproduce` is not in it).

## 2026-10-30: the link budget's traces and the link-budget command (Phase 4a)

**No number changes.** The link budget is computed as before; its traces
and the new `link-budget` command only report it. The regression baseline
of all 31 templates passes unchanged.

## 2026-10-30: the lifetime's traces; a decay reaching the ground within a step

**One case that raised now gives a result.** Writing the lifetime's trace
found it. A decay step is at least one orbit. With the exponential
atmosphere and a large ballistic coefficient, the drag under the ground
blew the orbit up within a step: a negative semi-major axis, an
eccentricity of 6e26. Its drag rates then raised a `ValueError` in
`end_of_life` instead of re-entering. The decay
now ends in that step, re-entered, with a warning.

| Case | Before | Now |
|---|---|---|
| Template 18, exponential atmosphere, a deorbit burn to 200 km, 5-year look-ahead | `ValueError: M2E() received e = 5.9376078822461745e+26` | re-enters after 13644914.605955968 s (0.432 years), the last of 183 steps 0.06 days long, with the warning |

The new branch is reached only where the orbit half-way through a step,
or at its end, is no longer an ellipse. Every other decay takes the same
path, step for step. Where the end-of-step orbit was no longer an ellipse
but the old code stopped without raising, the lifetime is the same; the
curve's last perigee is now 0 km (it was a meaningless negative height),
and the warning is added. The regression baseline
of all 31 templates passes unchanged.

## 2026-10-30: the budget's calculation traces (Phase 4a)

**No number changes.** Each number of the propellant budget now carries
how it was computed. The numbers are computed as before; the regression
baseline of all 31 templates passes unchanged.

## 2026-10-30: the orbit controllers' rules, as parameters (Phase 3a)

**One number changes: GEO station keeping's J22 and lambda22.** The nine
controller rules keep their values. The triaxiality GEO station keeping
plans its east-west burns with had no recorded source. It now comes from
the GGM03S field the run loads (`docs/models/constants.md`): J22
1.81554e-6 → 1.8155875285019523e-6 (+2.6e-5), lambda22 -14.928 deg →
-14.928879893153685 deg.

| Output, template 03 (`geo-sat-1`, 45 days) | Before | Now |
|---|---|---|
| East-west delta-V | 0.313209954537848 m/s | 0.3132147112725057 m/s (+1.5e-5) |
| Total delta-V | 4.4083291060238965 m/s | 4.40833386724845 m/s (+1.1e-6) |
| Propellant remaining | 48.87732217238854 kg | 48.87732096106767 kg |
| Final position | (-38105179.678, 18043508.381, 140246.380) m | (-38105177.890, 18043512.029, 140246.372) m (4.1 m) |

The regression baseline of all 31 templates passes at its tolerance (1e-6
of each quantity's scale), so it is not rewritten.

## 2026-10-30: the rest of the one set of constants (Phase 3c, completed)

**Numbers change; one is a defect.** Phase 3c left copies behind; checking
the audit's Section 4 against the registry found them. They now take
`spacemissionstudio.constants`:

- **The Earth's rotation angle in the pass predictions and the GEO
  elements counted a fixed 37 leap seconds** (`_TT_MINUS_UTC_S = 69.184`
  in `orbit_design` and `scenario_checks`). That is right only from 2017:
  for an earlier epoch the Earth was turned too far, by 0.0042 deg per
  missing leap second. For a 2010 epoch, 3 s short, the error is
  0.0125 deg, a quarter of a 0.05 deg GEO box. Both now take TDB from
  `time_system`, with the leap seconds of the date (ERFA's table), as
  the simulation does.
- **The Earth's rotation rate is SPICE's.** It is now the rate of
  pck00010's prime meridian (IAU 2009, 360.9856235 deg/day, the IAU_EARTH
  model the pass predictions and GEO elements already used). It replaces
  two values:
  - astroConstants.h's 2 pi / 23.9345 h, a rounded sidereal day 1.2e-6
    slow (the lifetime's co-rotating atmosphere);
  - GEO station keeping's own 7.2921159e-5 rad/s.
- **No number changes:** g0 (9.80665 m/s^2, in seven modules), the speed
  of light, the ODM writer's GM and Explain's body radii were copies of
  the same values.

| Output | Before | Now |
|---|---|---|
| GEO elements at 10 deg E (`orbit_design.geostationary_elements_deg`), true anomaly, epoch 2010-01-01T00:00:00 | 20.425889645703137 deg | 20.413355029420927 deg (-0.0125 deg: 3 leap seconds) |
| The same, epoch 2016-06-30T12:00:00 | 18.817643395159394 deg | 18.81346571771428 deg (-0.0042 deg: 1 leap second) |
| The same, epoch 2026-11-01T00:00:00 | 320.03916764538735 deg | 320.03916150983423 deg (-6.1e-6 deg: TDB - TT, 1.5 ms) |
| Earth rotation angle of the pass predictions, epoch 2010-01-01, t = 1 h | 23017.323058780818 rad | 23017.322840010493 rad (-2.2e-4 rad) |
| Lifetime, template 18 (`leo-sat-1`), 30-year look-ahead | 28131146.015538994 s | 28131145.524166778 s (-0.49 s of 326 days, -1.7e-8) |
| Lifetime, template 22 (`my-sat`) | 448726522.39818966 s | 448726512.5553172 s (-9.8 s of 14.2 years, -2.2e-8) |
| GEO station keeping's Earth rotation rate | 7.2921159e-5 rad/s | 7.292115373194001e-5 rad/s (-7.2e-8) |

Pass predictions, at their 30 s sampling, are unchanged for template 26
and for a copy of it moved to 2010. Every template's epoch is in 2030, so
the leap-second defect touched none of them. The regression baseline of
all 31 templates passes at its tolerance (0 of 31 differ), so it is not
rewritten. `tests/test_constants.py` now also fails if any module writes
one of the set's values as a number of its own.

## 2026-10-30: the Assumptions page (Phase 3d)

**No number changes.** A page of the scenario editor that shows the
parameters and writes the project configuration file; no calculation
changed, and the regression baseline of all 31 templates passes unchanged.

## 2026-10-30: one set of physical constants (Phase 3c)

**Numbers change, below what any output prints.** The decision (the
transparency audit's Section 10, question 2; `docs/models/constants.md`):
SpaceMissionStudio's own calculations take Basilisk's constants, the ones
every simulated orbit uses, from one module (`spacemissionstudio.constants`).
Five sets were in the code; the modules that already held Basilisk's values
keep them exactly (the same floating-point numbers), and these change:

| Output | Constant before | Constant now | Value before | Value now |
|---|---|---|---|---|
| Thermal sensor temperature (template 20, `sat-1.sensor.therm-1`), through the solar flux's distance scaling | AU 149 597 870 700 m (IAU 2012) | 149 597 870 693 m (Basilisk) | 81.14740754499958 °C | 81.14740753540956 °C (largest change over the run: 9.6e-9 °C, 1.1e-10 of the scale) |
| Solar flux at a given Sun distance (`environment_models.solar_flux_at_distance_w_m2`), e.g. at 1 IAU AU | as above | as above | 1361.0 W/m^2 | 1360.9999998726319 W/m^2 (-9.4e-11) |
| Gravity-truncation estimate (Explain's gravity fidelity), degree 0 at 400 km | GGM03S: GM 3.986004415e14 m^3/s^2, R 6 378 136.3 m, J2 1.08263e-3 | Basilisk: 3.98600436e14, 6 378 136.6 m, 1.082616e-3 | 0.02495128850121258 m/s^2 | 0.024950967858611308 m/s^2 (-1.3e-5) |
| The same, degree 20 at 400 km | as above | as above | 2.0382206775595973e-05 m/s^2 | 2.0382232312299818e-05 m/s^2 (+1.3e-6) |
| Scenario checks: pass predictions, orbit warnings | GM 3.986004415e14 (labelled as Basilisk's, which it is not), J2 1.0826e-3, WGS-84's 6 378 137 m for the surface | the one set | unchanged in every printed digit across all 31 templates (pass summary, fidelity notes, first three passes to 0.1 s, orbit warnings) | |

The regression baseline of all 31 templates passes unchanged at its
tolerance (1e-6 of each quantity's scale); the thermal sensor's change,
1.1e-10, is far below it, so the baseline is not rewritten.

Two rules change without changing a number at the defaults:
- the scenario checks' "re-enters within about an orbit" now uses
  `lifetime.reentry_altitude_km` instead of a 120 km of their own, which a
  project changing the parameter did not move;
- the run's 100 km re-entry altitude is the parameter
  `dynamics.reentry_altitude_km`, and its warnings print it.

## 2026-10-30: the environment's data rules, as parameters (Phase 3a)

**No number changes.** MSFC's 132-month repeat and the 3-day TLE age
warning are named parameters with the same values; the regression
baseline of all 31 templates passes unchanged. A resolved space-weather
file keeps its name at the default repeat, so cached files are reused.

## 2026-10-30: the dynamics' integration and run control, as parameters (Phase 3a)

**No number changes.** The adaptive integrators' tolerances (1e-10
relative, 1e-8 absolute), the re-entry checks (every 6 h, every 300 s
below a 200 km perigee) and the two-body runs' 1 % conservation check are
named parameters with the same values; the regression baseline of all 31
templates passes unchanged. The conservation warning writes its limit
from the value now ("{limit * 100:g}%"), "1%" as it printed before.

## 2026-10-30: how a run's results are read, as parameters (Phase 3a)

**No number changes.** The mean semi-major axis change's one-orbit window,
the 1 % sunlight that makes an eclipse umbra, the dashboard's 5° converged
pointing, and the overview's battery limit (empty, 0 of the capacity) are
named parameters with the same values; the regression baseline of all 31
templates passes unchanged, every figure and event as before.

## 2026-10-30: the link's and data handling's rules as parameters (Phase 3a)

**No number changes.** The link's closure rule (a margin of at least 0
dB), the "fixed" pattern's pointing loss (12 dB per (angle / beamwidth)^2,
at most 30 dB), the transmitter's 1 Mbit packets and the explanation's
10-minute pass are named parameters with the same values; the regression
baseline of all 31 templates passes unchanged, every link margin, closed
sample and downlinked bit as before.

The records are repaired: the headings of the registry's and the
reproduction bundles' entries below were lost when the entries above them
were added, and are restored.

## 2026-10-30: the lifetime's rules as parameters (Phase 3a)

**No number changes.** The lifetime's rules moved from module constants to
named parameters with the same values; the regression baseline of all 31
templates passes unchanged, every lifetime and re-entry date as before.

## 2026-10-30: the parameter registry, first area the propellant budget (Phase 3a, 3b)

**No number changes.** The budget's rules moved from module constants to
named parameters with the same values. The regression baseline of all 31
templates differs only in the run provenance's new `configuration` field
(no file, no overrides); every budget row, margin label, note and total is
as before. With no configuration file, every parameter has its default.

## 2026-10-29: reproduction bundles (Phase 2h)

**No number changes.** The bundle and `reproduce` read and write files
around a run; no engine code changed, and the regression baseline of all
31 templates passes unchanged.

## 2026-10-29: the effective configuration (Phase 2c)

**No number changes.** In the regression baseline, each of the 31
templates differs only in the four new provenance fields:
`effective_defaults`, `device_parameters`, `effective_config_note` and
`scenario_file_migrations`, the last empty because the baseline runs the
service directly. The record notes the defaults the engine already applied
and reads back the values Basilisk's factories already gave. It changes
none of them, and every series, event, figure and other record is as before.

## 2026-10-29: the records of a lifetime, a budget, a batch and a SIL run (Phase 2g)

**No number changes.** The regression baseline of all 31 templates differs
only in two new fields of each lifetime, `area_m2` and `drag_coeff`: the
area and drag coefficient the decay already used, now kept on the result
(14 templates have a spacecraft with drag). Every lifetime, re-entry date,
budget row and total is as before. The space-weather files a lifetime or
budget read (`data_files`) are left out of the baseline, as the run's are.

## 2026-10-29: the run record (Phase 2a, 2b, 2d, 2f)

**No number changes.** The regression baseline of all 31 templates differs
only in two new provenance fields, `scenario_file` and
`scenario_file_sha256` (empty in the baseline, which runs the service
directly). The data files' records, excluded from the baseline as they
differ from computer to computer, gain the SHA-256 of files over 32 MB and
of installed kernels, and the MSFC prediction file where a run used it.

## 2026-10-29: GUI defaults (audit 3.4, 3.7, 3.9)

**Saved scenarios:** no number changes. The regression baseline (31
templates) passes unchanged, and the gains the controller applies are the
same. What changes is what a user starts from in the GUI:

| Defect | Output | Case | Before | After |
|---|---|---|---|---|
| 3.4 | Attitude gain K and rate gain P shown when unticked | The default spacecraft (10 kg*m^2) | 3.5 and 30 (not what is applied) | 0.03889 and 0.3333 (applied, before and after) |
| 3.7 | A new dispersion from **Add** | A spacecraft of 150 kg dry mass | dry mass uniform in [0, 1] kg: every run 0 to 1 kg | dry mass uniform in [150, 150] kg: no spread until one is set |
| 3.9 | Receive gain of a new ground station made in the GUI | Any | 45 dBi | 0 dBi, the schema's default, as a station written without the field |

- **3.9:** a link margin to a station made in the GUI from now on is 45 dB
  lower than one made the same way before, until its gain is set. A
  station already in a scenario keeps its gain.
- Checked by the tests listed in `docs/ui/TEST_CHANGES.md` (each fails on
  the code before).

*No entries yet: the baseline was recorded on 2026-10-29 (develop
20d80d67a), with no change of any number.*

## 2026-10-29: engine and command-line defects (audit 3.1-3.3, 3.5, 3.6, 3.11, 3.13, 3.14)

**Templates:** no recorded number of any of the 31 templates changes. The
baseline differs only in two new provenance fields, `central_body` and
`central_body_mu_m3_s2` (template 01: `"earth"`, 3.98600436e14 m^3/s^2),
which the baseline now holds. Checked with
`scripts/update_golden_outputs.py` before the baseline was rewritten.

The fixes change results the capped runs do not reach (the orbit-number
axis is not in the baseline; template 29's ROE controller makes no burn
in the first 6 hours). Measured on the templates' full runs and on the cases
of the new tests:

| Defect | Output | Case | Before | After |
|---|---|---|---|---|
| 3.1 | Orbit-number axis | A circular 400 km Mars orbit over 2 days (24.41 orbits), recorded every 600 s | 312.41 | 24.41 |
| 3.1 | Orbit-number axis | The same, recorded every 1800 s | 216.41 | 24.41 |
| 3.1 | Orbit-number axis, at the end of the run | Template 31 (Eros), its full 2 days, recorded every 60 s | 220582.58 | 2.58 |
| 3.1 | Orbit-number axis, at the end of the run | Template 30 (Mars), its full 2 days, recorded every 60 s, also thinned to 600 or 1800 s (its 20 h orbit is sampled finely enough with either GM) | 2.40 | 2.40 |
| 3.14 | Run summary, mean semi-major axis change | A Mars orbit (period 7083 s, three orbits) whose mean semi-major axis falls 300 m over the run and wobbles 2 km at the orbit period; true change over the averaged span 0.200 km | -3.110 km | -0.200 km |
| 3.5 | Run summary, delta-V | Template 29 (ROE helix), its full 4 days: follower-1 | 0.000 m/s | 0.588 m/s |
| 3.13 | Time to a `propagate` stop epoch | From 2016-12-31T23:59:00 to 2017-01-01T00:01:00 UTC, across the leap second | 120 s | 121.00000004 s (the 4e-8 s is the TDB-TT term) |

- **3.1, 3.14:** the orbit period came from Earth's GM for every central
  body. Earth runs are unchanged: their GM is the same constant
  (3.98600436e14 m^3/s^2). A run recorded before the GM was kept takes it
  from the body its inertial frame names.
- **3.5:** the ROE formation controller's delta-V was left out of the
  run's delta-V figure; its propellant was already counted.
- **3.13:** any stop epoch not across a leap second moves by the change of
  TDB - UTC between the two epochs: at most about 3.3 ms, twice the
  1.66 ms amplitude of TDB - TT.
- **Not numbers:** a run on predicted Earth orientation now lists the note
  among its warnings (3.6); a check that could not run says
  `check not run: ...` (3.11); a run split into segments records the
  whole run's provenance (3.3); exit statuses change as ICD-02 now gives
  them (3.2: `monte-carlo` with a failed run 4 to 3, `kernels-status` with a
  kernel missing 1 to 2, `fsw-status` stale and `sil --max-error` over the
  limit 2 to 5).

Checked by the new tests listed in `docs/ui/TEST_CHANGES.md` (each fails
on the code before) and the regression baseline.

## 2026-10-29: the baseline

Recorded on develop 20d80d67a, with no change of any number.
