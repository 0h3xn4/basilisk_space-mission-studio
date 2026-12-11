# Audit, Phase 1, area 1: simulation correctness

Scope: bugs, unhandled errors, edge cases, and unit, frame, time-scale or
numerical errors in SpaceMissionStudio's simulation path, including its
Basilisk interfaces. Read only: no code was changed.

- Baseline: `develop` at `c48228f` (2026-12-11), SpaceMissionStudio 2.24.0,
  Basilisk 2.12.0 (PyPI wheel, "qualified"), Python 3.14.6, Linux.
- Not audited as finished work: NEPTUNE (PR #417, parked) and
  firmware-in-the-loop (PR #424, in progress).
- Earlier audit: `SpaceMissionStudio/AUDIT.md` (3.0.0, 2026-10-12) and the
  2026-10-27 follow-up. Every finding below is new; none is in
  `AUDIT.md` or `BACKLOG.md`.

## Summary

| ID | Severity | Finding | Confirmed by |
|---|---|---|---|
| SIM-01 | High | RK2 and Euler give orbits kilometres wrong at the default 10 s step, with no warning | reproduced |
| SIM-02 | Medium | An epoch outside the DE430 ephemeris passes validation, then SPICE kills the process | reproduced (CLI) |
| SIM-03 | Medium | "Compute RAAN for LTAN" is off by 0.4 deg (frame) plus up to 4 deg (true vs mean Sun) | measured against SPICE |
| SIM-04 | Medium | OEM export interpolates across impulsive burns (one segment per spacecraft) | reproduced |
| SIM-05 | Medium | Pass and eclipse durations, and the "Contact time" figure, are short by about one sample | reproduced |
| SIM-06 | Medium | Eclipse and solar-panel series are one dynamics step late against the position | reproduced (exact) |
| SIM-07 | Medium | Classical elements around Mars, the Moon or a small body are referred to Earth's J2000 equator | code reading + computed |
| SIM-08 | Low | Station access uses geocentric elevation; the elevation series is geodetic, and they disagree | reproduced |
| SIM-09 | Low | Mean-element angles are not wrapped (mean RAAN -101 deg vs osculating 259 deg; mean argp to 920 deg) | reproduced |
| SIM-10 | Low | "Record every" is silently rounded up to a multiple of the step (45 s gives 60 s) | reproduced |
| SIM-11 | Low | Inclination outside 0 to 180 deg is accepted without a warning | reproduced |
| SIM-12 | Low | Ground map and 3D ground track are up to 21 km off the simulation's own Earth-fixed frame | measured against SPICE |
| SIM-13 | Low | Stale accuracy claim in `planet_rotation.py` | measured |

No finding is rated critical. The one high finding needs the user to choose
`rk2` or `euler`, which the GUI offers in the same list as the default.

## Findings

### SIM-01. RK2 and Euler give orbits kilometres wrong at the default step, with no warning

- **Severity:** High (silently wrong results).
- **Where:** `spacemissionstudio/schema/scenario.py:3432` (`SUPPORTED_INTEGRATORS`
  offers `euler`, `rk2`), `gui/propagation_setup_dialog.py:432-442` (the
  integrator list), `engine/scenario_checks.py:732-742` (`_step_warnings`
  checks the step only, for any integrator),
  `config/parameters.py:301` (`dynamics.conservation_tolerance` = 1 %),
  `USER_MANUAL.md:916` ("Keep the dynamics step at 60 s or less. Above 60
  s, the orbit loses accuracy with each integrator").
- **What happens:** Template 01 (400 km circular LEO, two-body), one day,
  default 10 s step, position after one day against the rkf78 run:

  | Integrator | Error after 1 day | Pre-run warnings | Run warnings |
  |---|---|---|---|
  | rkf78 | 0 (reference; 0.10 m from Kepler) | none | none |
  | rk2 | **1 947 km** | none | none |
  | euler | 12 957 km | none | energy and momentum drift |

  A 0.3-eccentricity orbit with rk2 at 10 s is 110 km off Kepler after a
  day. The step check (`checks.long_step_s` = 60 s) was calibrated with
  rkf78 only, and the energy-drift check's 1 % limit is too loose to catch
  an rk2 error of this size. The manual's sentence reads as if 60 s were
  safe for every integrator.
- **Consequence:** an analyst who picks `rk2` "because it is faster" gets
  a plausible-looking orbit that is a full orbit-arc wrong, with nothing in
  the Problems panel.
- **Confirmed:** reproduced (scratch script `c2_lowint.py`, Kepler check
  `c1_kepler.py`).
- **Proposed fix:** either remove `euler`/`rk2` from the GUI list (keep
  them for the API and the file format), or add a pre-run warning keyed on
  the integrator: for `euler`/`rk2` the step must be far smaller (a
  per-integrator `long_step_s`, measured the way E3 was). Correct the
  manual sentence. Consider a tighter conservation tolerance for
  two-body runs (rkf78 drifts far below 1e-6). Removing the choice from
  the GUI changes public behaviour: **owner decision**.

### SIM-02. An epoch outside the DE430 ephemeris passes validation, then SPICE kills the process

- **Severity:** Medium (crash with loss of unsaved work in the GUI, from a
  typo in a date).
- **Where:** `schema/scenario.py:4042-4054` checks the ephemeris span only
  for small bodies (`_validate_small_body`); nothing checks DE430's span
  (1549-12-21 to 2650-01-25) for the planets.
- **What happens:** template 02 (Earth with Sun and Moon) with
  `epoch_utc = "2700-01-01T00:00:00"`: `validate` passes, no plausibility
  warning, and the run ends in `SPICE(SPKINSUFFDATA) ... Insufficient
  ephemeris data ... SUN relative to EARTH`, then the process exits with
  status 1 (SPICE's default ABORT action). The GUI runs the simulation in
  a `QThread` of the same process (`gui/run_worker.py`), so the whole app
  would close (by code reading; not run in the GUI). Template 01 (no
  third bodies) runs at the same epoch.
- **Confirmed:** reproduced with the API (`c11_epoch.py`).
- **Proposed fix:** in `Scenario.validate`, refuse a run whose span
  (epoch to epoch + duration, and the Mission Sequence's span) leaves the
  loaded planetary ephemeris when any SPICE body other than the central
  body is tracked, or always, for simplicity. Refusing such files at load
  is a behaviour change: **owner decision**.

### SIM-03. "Compute RAAN for LTAN" is off by 0.4 deg, plus up to 4 deg

- **Severity:** Medium (wrong design input for Sun-synchronous orbits).
- **Where:** `engine/orbit_design.py:117-150` (`_sun_right_ascension_deg`,
  `raan_for_ltan_deg`), used by the Orbit page button
  (`gui/orbit_ic_widget.py`).
- **What happens:** two independent errors.
  1. **Frame:** the Astronomical Almanac formula gives the Sun's right
     ascension in the mean equator and equinox *of date*. The RAAN is
     then entered as an EME2000 (J2000) element. Against SPICE (DE430,
     J2000) the helper's Sun RA is 0.40 to 0.44 deg high in 2030, the
     precession since 2000. That is about 1.7 min of LTAN.
  2. **True vs mean Sun:** the helper uses the true (apparent) Sun, so
     its "local time" is apparent solar time. LTAN is normally stated in
     mean solar time (the mean Sun's RA). The difference is the equation
     of time: measured +3.6 deg (14.2 min) on 2030-02-11 and -4.1 deg
     (-16.5 min) on 2030-11-03.
  For a 10:30 LTAN with an epoch in early November, the orbit gets a
  mean-solar LTAN of about 10:47.
- **Confirmed:** measured against SPICE (`c4_ltan.py`).
- **Proposed fix:** compute the mean Sun's RA (or apply the equation of
  time) and rotate it into J2000 (subtract the precession, or take the
  Sun from SPICE and the mean-Sun offset analytically). State in the
  tooltip and the manual which convention LTAN uses. This changes the
  helper's output: **owner decision** (it is a computed value, not a
  saved one).

### SIM-04. OEM export interpolates across impulsive burns

- **Severity:** Medium (an exported ephemeris is wrong near each burn for
  whoever reads it: GMAT, STK, an ops team).
- **Where:** `engine/ccsds_odm.py:880-912` (`oem_from_result` writes one
  segment per spacecraft with `INTERPOLATION = HERMITE`/`LAGRANGE`, degree
  7).
- **What happens:** template 08 (one 50 m/s VNB burn), `run --oem`: one
  `META_START` block. A leave-one-out 8-point Lagrange interpolation of
  the OEM's own states is good to 0.7 mm (median) but **143 m** at the
  state next to the burn. A larger burn gives a proportionally larger
  error. CCSDS 502.0-B-3 expects a new segment at a discontinuity, so that
  readers do not interpolate across it.
- **Confirmed:** reproduced (`run --oem` and `c5_oem.py`).
- **Proposed fix:** split the OEM into segments at each impulsive
  maneuver and Lambert burn (the Mission Sequence knows their times), with
  the state just before and just after the burn at the same epoch in the
  two segments. This changes a generated output file: **owner decision**,
  with a decisions entry.

### SIM-05. Pass and eclipse durations, and "Contact time", are short by about one sample

- **Severity:** Medium (a figure that goes into reports is biased low).
- **Where:** `engine/events.py:214-252` and every other `make()` there
  (start = first sample in the event, end = last sample in it);
  `engine/run_summary.py:290` (Contact time = sum of those durations).
- **What happens:** template 01 with a Berlin station (10 deg mask), one
  day:

  | Step / record | Passes | Contact time | Durations [s] |
  |---|---|---|---|
  | 1 s / every step (reference) | 4 | 1 061 s | 242, 359, 376, 84 |
  | 30 s / every step | 4 | 930 s (-12 %) | 210, 330, 360, 30 |
  | 10 s / record every 60 s | 4 | 780 s (-26 %) | 180, 300, 300, **0** |

  A one-sample pass is reported with a duration of 0 s. The same rule
  shortens eclipses, thruster firings, downlinks and the other events.
  The data downlinked is not affected (it is integrated inside the run).
- **Confirmed:** reproduced (`c8_pass.py`).
- **Proposed fix:** take each edge at the midpoint between the last
  "off" and the first "on" sample (or interpolate the crossing of the
  elevation mask / illumination threshold), so a duration is unbiased;
  show the timing resolution next to Contact time. Changes events.csv and
  the summary figures: **owner decision**.

### SIM-06. Eclipse and solar-panel series are one dynamics step late

- **Severity:** Medium (event times and plotted series are shifted by one
  step: 10 s by default, 30 to 60 s in several templates).
- **Where:** `engine/service.py:1568` (eclipse module at priority 370),
  `:1872` (solar panel at 50), `:1759` (spacecraft at 10). In a Basilisk
  task the higher priority runs first, so the eclipse and the panel read
  `scStateOutMsg` written at the previous tick, while the recorders store
  the result under the current tick's time.
- **What happens:** template 08 (10 s step). The recorded illumination
  factor at time t equals an independent conical-shadow computation
  (SPICE Sun, the recorded position) at **t - 10 s**, to three decimals, at
  every penumbra sample checked, e.g. t = 1300 s: recorded 0.816,
  independent at t 0.000, at t - h 0.816. Eclipse entries and exits are
  therefore reported one step late, while ground-station access
  (`groundLocation` runs after the spacecraft) is on time. The forces
  themselves are not wrong: SRP during the step from t - h to t uses the
  eclipse state at t - h, which is Basilisk's normal ordering.
- **Confirmed:** reproduced exactly (`c6_ecl.py`).
- **Proposed fix:** do not change the module order (that would change
  SRP and power results). Instead stamp the eclipse and panel recordings
  with the time of the state they were computed from (t - one step), or
  record them from a module that runs after the spacecraft. Changes
  output timestamps: **owner decision**. Check other modules that run
  before the spacecraft and are recorded (atmosphere density, magnetic
  field, CSS, power sinks) for the same shift.

### SIM-07. Classical elements around other bodies are referred to Earth's J2000 equator

- **Severity:** Medium (a "polar" Mars orbit is not polar; also a human
  factors issue).
- **Where:** `engine/service.py:320-345` (`_orbit_ic_to_rv`: elements to
  r, v in frame N for every central body), `:775-838` (osculating
  elements from r, v in N), `gui/orbit_ic_widget.py:80-85` and `:347-352`
  (the frame label says "EME2000 ... centred on the central body"; the
  inclination tooltip says "relative to Earth's equator"), the glossary
  in `USER_MANUAL.md:3319` ("the angle to the equator").
- **What happens:** for Mars, the Moon or Eros, the inclination, RAAN and
  argument of periapsis are measured from Earth's mean equator of J2000,
  not the body's equator. Mars' pole (pck00010: RA 317.68 deg, Dec 52.89
  deg) is 37 deg from N's z axis, so `i = 90 deg, RAAN = 0` around Mars is
  66 deg from Mars' equator (computed). Template 31 shows the workaround:
  it sets RAAN 11.35 deg by hand so that `i = 90 deg` is polar for Eros.
  The result series `orbit_elements.*` use the same frame.
- **Confirmed:** code reading, plus the angle computed from pck00010.
- **Proposed fix:** offer "body equator of date (IAU)" as the element
  frame for non-Earth central bodies (rotate with the body's pole at the
  epoch, from SPICE), and show the frame in the element result series'
  names or headers. Until then, say in the Orbit page, for non-Earth
  bodies, that the elements are Earth-equator J2000 elements. A new frame
  option changes the file format: **owner decision**. Pass to the human
  factors thread.

### SIM-08. Station access uses geocentric elevation; the elevation series is geodetic

- **Severity:** Low (up to about 0.19 deg; a few seconds at pass edges).
- **Where:** `engine/fsw.py:1429` (`gl.minimumElevation`: Basilisk
  applies it to its geocentric elevation), `engine/service.py:3412-3428`
  (`has_access` is Basilisk's; `elevation` is converted to geodetic by
  `geodesy.geodetic_elevation_azimuth`).
- **What happens:** Berlin, 10 deg mask, template 01, one day: two samples
  where the reported (geodetic) elevation is 10.03 deg but `has_access` is
  0. Passes, contact time, Mission Sequence `pass_start`/`pass_end`, data
  downlink and the link gate all use the geocentric test; the plot the
  user checks them against uses the geodetic one. The geodetic elevation
  itself matches an independent SPICE (IAU_EARTH) computation to 1e-13
  deg.
- **Confirmed:** reproduced (`c3_gs.py`).
- **Proposed fix:** compute access from the geodetic elevation: a small
  module after `groundLocation` that rewrites `hasAccess` from `r_BL_L`
  and the site's two latitudes (no Basilisk change), or at least for the
  recorded series and events. Changes access results slightly: **owner
  decision**.

### SIM-09. Mean-element angles are not wrapped

- **Severity:** Low (misreadable plots and CSVs; wrong if anyone averages
  them).
- **Where:** `engine/service.py:841-903` (`_mean_elements` copies
  `clMeanOscMap`'s angles as they come), `engine/mean_elements.py:91-115`.
- **What happens:** template 08 CSVs: osculating RAAN 4.52 rad (259 deg),
  mean RAAN -1.76 rad (-101 deg), the same plane; mean argument of
  periapsis from 3.14 to 16.05 rad (920 deg) and jumping by about 4 pi
  between neighbouring samples; mean true anomaly in [-pi, pi] while the
  osculating one is in [0, 2 pi).
- **Confirmed:** reproduced (`run` of template 08, CSVs).
- **Proposed fix:** wrap RAAN, argument of periapsis and anomaly to
  [0, 2 pi) like the osculating set (the Explain traces and Monte Carlo
  statistics then read the same convention). Changes output values:
  **owner decision** (golden files).

### SIM-10. "Record every" is silently rounded up to a multiple of the step

- **Severity:** Low.
- **Where:** `engine/service.py:2764-2768` (`msg.recorder(interval)`),
  `schema/scenario.py:3488` (only the range is checked),
  `gui/propagation_setup_dialog.py:420-430`.
- **What happens:** step 30 s, "Record every" 45 s gives samples every
  60 s; 100 s gives 120 s. Basilisk's recorder only fires on task ticks.
- **Confirmed:** reproduced (`c7_rec.py`).
- **Proposed fix:** a validation warning (or snap the field to a multiple
  of the step in the GUI), and state the effective interval in the
  provenance.

### SIM-11. Inclination outside 0 to 180 deg is accepted

- **Severity:** Low.
- **Where:** `schema/scenario.py:524-545` (`OrbitIC.validate` checks the
  angles are finite, not their range).
- **What happens:** `inclination_deg` 200 and -10 validate with no
  warning; Basilisk builds the equivalent orbit (i = 160 deg with the
  node and periapsis turned 180 deg, or i = 10 deg mirrored), so the
  results show an inclination that is not the one typed. A sign slip is
  not caught.
- **Confirmed:** reproduced (`c10_val.py`).
- **Proposed fix:** refuse an inclination outside [0, 180] deg (behaviour
  change: **owner decision**) or warn.

### SIM-12. Ground map and 3D ground track are up to 21 km off the simulation's Earth-fixed frame

- **Severity:** Low (display only).
- **Where:** `engine/scene3d.py:126-144` (`earth_rotation_angle`,
  `sun_direction_eci`), `:229-236` (`ground_track_deg` rotates J2000
  positions by the Earth rotation angle about N's z),
  `gui/ground_map_widget.py`.
- **What happens:** ERA rotates the celestial intermediate frame, not
  J2000, so precession and nutation since 2000 are left out, and the Sun
  comes from a mean-of-date formula (0.4 deg from J2000, see SIM-03).
  Template 08 positions against SPICE `IAU_EARTH`: latitude up to 0.17
  deg off, longitude -0.89 to +0.44 deg, ground distance up to **21 km**.
  The terminator and the station visibility circles share the error.
- **Confirmed:** measured against SPICE (`c12_track.py`).
- **Proposed fix:** take the Earth-fixed rotation the run used (SPICE
  `pxform` J2000 to the run's Earth frame) for the map, or record the
  run's `J20002Pfix`; take the Sun from SPICE.

### SIM-13. Stale accuracy claim in `planet_rotation.py`

- **Severity:** Low (documentation).
- **Where:** `engine/planet_rotation.py:31-33` ("two-body at 10 s within
  1 mm of Kepler").
- **What happens:** template 01, rkf78, 10 s, one day: 0.10 m from Kepler
  (still very good; e = 0.3 at 60 s: 0.03 m). The claim may have been
  measured on another orbit.
- **Confirmed:** measured (`c1_kepler.py`).
- **Proposed fix:** restate the measured figure and the orbit.

## Checked and found sound

- **Two-body propagation (rkf78/rkf45):** circular LEO 0.10 m/day at
  10 s; e = 0.3 at 60 s 0.03 m; e = 0.7 rkf45 at 60 s 9.7 m.
- **Geodetic elevation of a station:** matches SPICE `IAU_EARTH` plus
  WGS-84 to 7e-14 deg.
- **Time scales:** UTC to TDB (`time_system`), Mission Sequence stop
  epochs in TDB, CCSDS TT and TDB epochs to UTC (round trip 0 s and under
  1 ms), the SPICE epoch string (locale-safe month names).
- **TLE input:** TEME to EME2000 matrix order and signs (read; the
  existing tests compare with SPICE).
- **Maneuver frames:** VNB (V, h, V x h) and RTN as GMAT defines them;
  Lambert uses the central body's GM (two-body only; see L28 of the old
  audit).
- **Mission Sequence timing:** stops snap down to the task grid and the
  burn, report and recorded jump agree (`c9_grid.py`).
- **Mid-step planet orientation** (`planet_rotation.py`): consistent with
  Basilisk's integration interval (message at t, integration from t - h).
- **Link budget formula** (EIRP, FSPL, N0, Eb/N0), the rocket equation and
  g0, the Walker phasing formula.

## Not verified

- The GUI was not run in this thread (area 2's job); SIM-02's effect on
  the GUI is from code reading.
- Windows: nothing in this thread ran on Windows.
- SIM-06 for the atmosphere, magnetic field, CSS and power sinks: same
  ordering by code reading, not measured.
- High-order gravity, drag, SRP and third-body accuracy against an
  external tool: not repeated (the 2026-10 Phase 3 GMAT comparison
  exists; this audit did not re-run it).
- Monte Carlo statistics, thermal, IDM import, budgets beyond the rocket
  equation: read only in part.

## Tests run

- Non-GUI suite (`pytest tests --ignore=tests/gui -n 4`): the first run
  in a fresh container gave 4393 passed, 52 skipped, 296 failed and 13
  errors, all from support data that was not yet downloaded
  ("support-data file de430.bsp is not installed ... does not download
  during a run"). After `spacemissionstudio kernels-status` had fetched
  the data, the 44 test files with a failure were run again: **990
  passed, 3 skipped, 0 failed**. So the existing tests pass; none of
  them catches SIM-01 to SIM-13.
- The GUI suite was not run in this thread.

## Noticed outside this area

- **Tests in a fresh environment (area 3/4):** the suite does not check
  for the support data up front, so a fresh container gives about 300
  failures that look like real bugs. `CLAUDE.md`'s install steps do not
  mention `spacemissionstudio kernels-status`. A session-level fixture
  that fails once with that hint would save the next person an hour.
- **Non-GUI tests need the Qt runtime (area 4):** without `libEGL.so.1`
  even `--ignore=tests/gui` stops with an `INTERNALERROR` from the
  pytest-qt plugin at configure time.
- **Name collision for AUDIT.md (coordinator):** `SpaceMissionStudio/AUDIT.md`
  already holds the 3.0.0 audit; the combined Phase 1 report needs
  another name or should replace that file on purpose.
- **Human factors (area 5):** SIM-01 (integrator list), SIM-03 (what
  LTAN means), SIM-05 (Contact time precision), SIM-07 (element frame
  for other bodies) and SIM-09 (angle conventions) are also slips a
  mission analyst would not notice.

## Method

Read `CLAUDE.md`, the earlier `AUDIT.md`, and in `engine/` the time,
frame, TLE, orbit design, service build (gravity, SPICE, atmosphere,
eclipse, recorders), mission engine, events, run summary, OEM export and
geodesy code, with the Basilisk 2.12.0 sources they call
(`gravityEffector.cpp`, `simIncludeGravBody.py`, `macros.py`). Each
finding was then checked with a short script against an independent
reference (Kepler's solution, SPICE with DE430 and pck00010, a 1 s
reference run). The scripts (`c1_kepler.py` to `c12_track.py`) are kept
in the project files folder under `audit/sim-correctness-scripts/`.
