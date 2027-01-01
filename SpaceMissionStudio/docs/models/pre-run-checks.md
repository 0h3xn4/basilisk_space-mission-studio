# Pre-run checks

A scenario gets these warnings before it runs. They find set-ups that
cannot do what they are configured for, so that you do not waste a run.

- **Scenario › Overview (Explain)** shows the scenario checks below.
- **The Problems panel** shows the plausibility checks while you type:
  - an initial orbit that cannot be flown: inside the Earth, an escape, a
    perigee below the ground or below the re-entry altitude;
  - a run outside the installed reference data;
  - a 3D model that is out of date;
  - the design checks of the 3D model of a spacecraft.
- **`spacemissionstudio validate`** prints the two kinds.

**Code:** `spacemissionstudio/engine/scenario_checks.py`.

- The checks are fast and never raise an error.
- A half-edited scenario gets no warning, not an error.
- A check that fails says "check not run", with the reason.

## The pass prediction

The app predicts the ground-station passes from the initial orbit of each
spacecraft:

- **The orbit:** Kepler's orbit, plus the secular drift of J2 when the
  gravity model includes J2. The prediction ignores maneuvers, drag and
  higher-order gravity.
- **The stations:** on the WGS-84 ellipsoid. The elevation is measured
  from the normal of the ellipsoid (ECSS-E-ST-10-09C 5.4.6a).
- **The rotation of the Earth:** the IAU_EARTH model that SPICE uses
  (pck00010).
- **Sampling:** the elevation is sampled every `pass_step_s` (30 s).
  - Thus the start and the end of a pass are known to that step.
  - The peak of a high pass can be up to about 1.5 deg low.
- **How far:** over the run, at most `pass_horizon_days` (7 days, "in the
  first week"). For a station without a pass in the run, the app looks
  `pass_lookahead_days` (2 days) further.

Earth only. A run about another body, or a TLE orbit that the app cannot
read, gets no prediction.

## The checks and their rules

Each warning names its rule (`engine/findings.py`). The rule gives:

- what the rule is;
- what it found, against its limit;
- why it is important;
- how to correct it, and how to override it.

`spacemissionstudio validate --explain` prints the rules. A warning never
stops a run. The run itself refuses only what it cannot do, and says so.

| Warning | Rule | It is given when | Parameters |
|---|---|---|---|
| A late first pass | `passes.late_first` | the first pass comes after `late_first_pass_fraction` of the run (0.5) | `late_first_pass_fraction` |
| No pass in the run | `passes.none_in_run` | none is predicted in the run; it says when the first comes | `pass_horizon_days` |
| No pass in the look-ahead either | `passes.none_in_lookahead` | none comes in the run or the look-ahead after it | `pass_lookahead_days` |
| Every step is recorded | `recording.every_step` | **Record every [s]** (`sim_settings.record_interval_s`) is 0 and a series would hold more than `many_samples` samples (1,000,000) | `many_samples` |
| Recording too coarse for the passes | `recording.coarse` | the shortest pass predicted over the first day lasts no more than `coarse_recording_factor` recording intervals (3) | `coarse_recording_factor` |
| A long dynamics step | `step.long` | with rkf45 or rkf78, the step is longer than `long_step_s` (60 s), or than `long_step_libration_s` (600 s) when every spacecraft flies a Sun-Earth libration-point orbit; with dp87, longer than `long_step_prince_dormand_s` (600 s, or `long_step_libration_s` if that is longer and every spacecraft flies such an orbit) | `long_step_s`, `long_step_libration_s`, `long_step_prince_dormand_s` |
| A long step for rk2 | `step.low_order` | with rk2, the step is longer than `long_step_rk2_s` (0.03 s), or the run has thrusters that fire in pulses | `long_step_rk2_s` |
| Recording rounded to whole steps | `recording.rounded` | **Record every [s]** is not a whole number of dynamics steps; it says the interval used | (none) |
| No sun sensor faces the Sun-pointing axis | `sensors.sun_sensor_facing` | no coarse sun sensor's normal is within the angle whose cosine is `css_facing_min_cosine` (0.5, 60 deg) of the axis the spacecraft keeps on the Sun | `css_facing_min_cosine` |
| A TLE far from the epoch | `tle.age` | the TLE's epoch is more than `tle.age_warning_days` from the scenario's | ([Environment data](environment-and-data.md)) |
| Perigee below the re-entry altitude (a plausibility check) | `orbit.perigee_reentry` | the initial perigee is below `lifetime.reentry_altitude_km` | ([Orbital lifetime](lifetime.md)) |

Other checks have no threshold. Each has its rule:

- **Plausibility:**
  - the orbit: `orbit.inside_body`, `orbit.escape`,
    `orbit.perigee_below_surface`, `orbit.inclination_range` (an
    inclination outside 0 to 180 deg, any central body);
  - drag around a body other than the Earth: `drag.no_atmosphere`. Only the
    Earth has an atmosphere model here, so the run refuses it;
  - the reference data: `space_weather.unreadable`,
    `space_weather.starts_late`, `space_weather.ends_early`,
    `earth_orientation.none`, `earth_orientation.not_covered`,
    `earth_orientation.predicted`;
  - the 3D model: `model.problem`, `model.stale`;
  - attitude gains that no longer match the bandwidth and damping they
    were worked out from: `attitude.design_stale`;
  - control gains that no module reads, because the spacecraft's own
    flight software chain has a controller: `attitude.gains_unused`;
  - a steering law that is too fast for its rate servo, so the attitude
    does not settle: `attitude.steering_too_fast`;
  - gains K and P that are too strong for the attitude control step, so
    the calculated loop is not stable: `attitude.gains_too_strong`. Only
    the standard controllers are checked, one axis at a time;
  - a controller of your own whose calculated loop is not stable, or that
    does not fit the flight software's step: `attitude.own_design`;
  - the design checks: `design.fov_obstructed`,
    `design.plume_impingement`, `design.mass_over_limit`,
    `design.envelope_protrusion`, `design.launcher_limit`
    ([Analyses built on the 3D model](model-analyses.md#design-checks-no-run)).
- **The scenario:**
  - Sun pointing without the Sun among the third bodies: there is no Sun
    direction, so the spacecraft never turns to it
    (`attitude.sun_missing`);
  - coarse sun sensors without the Sun among the third bodies: the run
    refuses them (`sensors.sun_missing`);
  - actuators without an attitude mode to command them: the run refuses
    them (`attitude.no_mode`);
  - a TLE that the app cannot read (`tle.unreadable`);
  - drag with point-mass gravity (`gravity.drag_point_mass`);
  - the euler integrator, at any step (`step.euler`): a one-day LEO
    orbit was thousands of km off even at 0.1 s (audit SIM-01);
  - facets with drag and SRP off (`facets.unused`);
  - station keeping with drag off (`station_keeping.no_drag`);
  - navigation errors that start again at each segment of a long run
    (`navigation.restart`);
  - a hill_pd follower whose thruster cannot hold its law
    (`formation.hill_pd_hold`, `formation.hill_pd_start`);
  - missing small-body data (`small_body.ephemeris_missing`,
    `small_body.shape_missing`);
  - more Monte Carlo processes than CPUs (`monte_carlo.processes`);
  - a nominal value outside its dispersion (`monte_carlo.nominal_outside`;
    Monte Carlo plan B6, decision MC-29). See below;
  - values read from a file (see below);
  - the rules of the installed plugins
    ([Add your own models and rules](../user-manual/plugins.md)).
- **A check that fails:** it says "check not run", with the reason
  (`check.not_run`).

**A nominal value outside its dispersion** (`monte_carlo.nominal_outside`):

- The check applies while Monte Carlo is on.
- It applies to a dispersion of the dry mass, the drag coefficient or
  the SRP coefficient.
- It finds bounds that do not contain the value of the spacecraft, or a
  normal dispersion whose mean is not that value.
- The other quantities are spread around the value of the spacecraft,
  or draw an attitude whose Euler angles are not unique. Thus the app
  does not check them.
- It is a check while you type: the Problems panel lists it.

**Values read from a file**
([Values read from a file](value-marks.md#values-read-from-a-file)):

- the file of the values has changed (`import.source_changed`) or is
  missing (`import.source_missing`);
- an item of a 3D model that its IDM-CIC file no longer has
  (`import.source_item_gone`);
- a device or a power budget that an IDM-CIC import added without its own
  values (`import.device_defaults`, `import.power_defaults`).

With a Mission Sequence, the app does not do the pass check: the length
of the run comes from its commands.

## Rules and parameters

Each rule is a named parameter, `checks.<name>`.

- `spacemissionstudio assumptions --area checks` lists the values in
  effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `checks.pass_step_s` | 30 | [s] | The pass prediction's sample spacing | SpaceMissionStudio's own choice: a LEO pass above 10 deg lasts several minutes; no derivation recorded for 30 s |
| `checks.pass_horizon_days` | 7 | [day] | How far passes are counted | SpaceMissionStudio's own choice, to keep the check fast |
| `checks.pass_lookahead_days` | 2 | [day] | How far past the run the first pass is looked for | SpaceMissionStudio's own choice (no derivation recorded) |
| `checks.many_samples` | 1,000,000 | [-] | The samples per series above which recording every step is flagged | SpaceMissionStudio's own choice (about 1.7 MB per simulated day for one LEO spacecraft; no derivation recorded for the limit) |
| `checks.coarse_recording_factor` | 3 | [-] | How many recording intervals a pass must outlast | SpaceMissionStudio's own choice (no derivation recorded) |
| `checks.long_step_s` | 60 | [s] | The dynamics step above which the run is flagged | SpaceMissionStudio's measurement (audit E3, again for B213-12): a one-day two-body run at 7000 km was under 1 cm off at 60 s, 0.7 m at 120 s, 4.8 m at 300 s, 7.5 m at 1800 s |
| `checks.long_step_libration_s` | 600 | [s] | The dynamics step above which the run is flagged when every spacecraft flies a Sun-Earth libration-point orbit | SpaceMissionStudio's measurement (decision LP-11): ten days on a 300,000 km Sun-Earth L2 halo were 0.1 m off at 60 s, 11 m at 600 s, 101 m at 1800 s, 404 m at 3600 s; Earth-Moon orbits keep `long_step_s` (13 km at 600 s) |
| `checks.long_step_prince_dormand_s` | 600 | [s] | The dynamics step above which a run with dp87 is flagged | SpaceMissionStudio's measurement (decisions LRI-5, MSE-1 and B213-12): thirty days in a 700 km Sun-synchronous orbit (degree 8, drag, SRP, Sun, Moon) against dp87 at 10 s were 11 m off at 120 s, 29 m at 300 s, 289 m at 600 s, 304 m at 900 s; rkf78 with the mid-step environment was 6.5 m off at 60 s |
| `checks.long_step_rk2_s` | 0.03 | [s] | The dynamics step above which a run with rk2 is flagged | SpaceMissionStudio's measurement (audit SIM-01), as for `long_step_s`: rk2 was 130 km off at 10 s, 1.05 km at 1 s, 10 m at 0.1 s, 0.9 m at 0.03 s (rkf45: 5 cm at 60 s) |
| `checks.late_first_pass_fraction` | 0.5 | [-] | How late in the run a first pass is flagged | SpaceMissionStudio's own choice (no derivation recorded) |
| `checks.css_facing_min_cosine` | 0.5 | [-] | How close to the Sun-pointing axis a sun sensor must face | SpaceMissionStudio's own choice (no derivation recorded) |

**Not parameters:**

- **The navigation build-up (0.41 flight-software steps per
  (bound/step)^2).** It was measured with Basilisk's `simpleNav`: 40
  seeds by 3 axes, at four bound/step ratios, 0.30 to 0.41, the largest
  used. It states how long the errors take to increase again: a measured
  fact, not a threshold.
- **Kepler's equation:** solved with 12 Newton iterations, far below the
  precision of the sampling.
- **The one-day window of the coarse-recording check:** it predicts the
  passes of the first day only, to stay fast.

## Assumptions

- **The orbit as configured.** The prediction ignores maneuvers, drag and
  higher-order gravity. Thus a prediction is usually within a minute over
  some hours in LEO, and less exact later.
- **A sun sensor faces the axis or does not:** the check uses the normal
  of the sensor only, not its field of view.

## Checked against

- `tests/test_scenario_checks.py`:
  - the passes of template 19 against an independent Basilisk run with
    the WGS-84 site (10.4 to 18.2 min, peak 61.6 deg);
  - the Cartesian and element forms agree;
  - each warning, a half-edited scenario, a check that fails.
- `tests/test_config.py`: each parameter changes what the checks predict
  or find. Each parameter at its default leaves that as it was.
