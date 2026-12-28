# Explain and the mission sequence

This page gives the rules behind two kinds of output:

- **Explain** (**Scenario › Overview**): a structured summary of what a
  scenario does. The app makes it again after each edit.
- **The numerical settings of the mission sequence:** the values that its
  commands use and that a scenario does not set.

**Code:** `spacemissionstudio/engine/scenario_explainer.py`,
`engine/mission_engine.py`.

- Explain never raises an error. A half-edited scenario gets a shorter
  summary.
- Its warnings come from the [pre-run checks](pre-run-checks.md). The
  rules below are Explain's own rules.

## The computed and overridden values

When the scenario marks values (see
[Computed and overridden values](value-marks.md)), a section of Explain
counts them. It lists each value that the scenario uses in place of the
computed one, with its reason and what it changes. The section reads the
marks. It has no rule of its own.

## Explain's rules

- **The Sun-synchronous label.** Explain labels an orbit "SSO" when all
  of these are true:
  - the orbit is given as classical elements;
  - the gravity model of its body includes J2;
  - its inclination is within `sso_tolerance_deg` (0.1 deg) of the
    Sun-synchronous inclination at its own semi-major axis and
    eccentricity.

  The tolerance is wide enough for the 2-decimal rounding of the
  templates' inclinations. It is narrow enough that an unrelated
  inclination (51.6 deg) never matches.
- **Differential drag in an ROE formation.** Explain gives a note when the
  two flat-plate ballistic coefficients are different by more than
  `differential_drag_fraction` (5 %) of the larger. The ballistic
  coefficient is the drag coefficient times the area over the dry mass,
  for the follower and for the chief. With facets, the area depends on
  the attitude, so Explain gives no note.
- **Passive safety of an ROE target.** A target is "not passively safe"
  when the closest radial/cross-track approach of the two orbits is no
  more than `passive_safety_margin_m` (1 m). Otherwise, Explain gives that
  approach.
- **The axis of the optical navigation camera.** With attitude, Explain
  gives a warning when the pointing axis of `locationPointing` (`pHat_B`)
  is more than `camera_axis_tolerance_deg` (1 deg) from the boresight of
  the camera.

## The Simulation section

Explain's **Simulation** section says how the run integrates and what it
builds. It has no rule of its own: it shows values that other pages
define.

| Part | What it shows | Source |
|---|---|---|
| Settings | The integrator, the integration step, the two tolerances of an adaptive integrator, the recording interval and the random seed | The scenario ([Integration](dynamics-run-control.md#integration)) |
| Tasks | Each task with its process, rate, period, priority and number of modules | The pipeline record of the last run |
| Modules | The number of modules and of flight software modules of each spacecraft, and of the shared modules | The pipeline record of the last run |
| Not modelled | Each force or model that the scenario leaves out: the gravity terms, third bodies, drag, solar radiation pressure, the Earth's albedo and infrared pressure, attitude | The scenario |

- **The tasks and the modules** come from the record of `pipeline.json`
  ([The pipeline](dynamics-run-control.md#the-pipeline)). Thus they
  agree with **Run › Pipeline** and `spacemissionstudio pipeline`.
- **Before a run,** or when the last run built another scenario, a note
  takes their place.
- **The record must be of this scenario:** the same name and the same
  spacecraft, in the same order. An edit after the run shows after the
  next run.

## How each tile was computed

Each tile of Explain has a trace (slice TR-R1b-13, decision TR-72).
**How was this computed?** on a tile opens it in the Trace panel.
`scenario_explainer.tile_traces` makes the traces in the same worker as
the explanation.

- **Spacecraft** (`explain.count`): the number of spacecraft. Each
  spacecraft is an input.
- **Duration** (`explain.run_length`): the Duration, in days. With a
  Mission Sequence, the sum of its propagate steps with a duration. A
  step until an epoch ends at that epoch, if it is later. A note counts
  the steps that stop at an event or a condition, and the finite burns:
  they are not in the sum.
- **Gravity** and **Mode** (`explain.setting`): the values as set, with
  their fields.
- **Orbit** (`explain.sso_test`): the rule of the Sun-synchronous label
  above. The inputs are i, a, e, the degree of the gravity model and
  the tolerance; the intermediate is the Sun-synchronous inclination at
  a and e. A note says when no inclination is Sun-synchronous there,
  or when the gravity has no J2.
- **Inclination** and **From the centre** (`explain.setting`): the
  values as set.
- **Altitude** (`explain.altitude`): h = a - R, with R the equatorial
  radius of the central body (`CENTRAL_BODY_EQUATORIAL_RADIUS_KM`).
  It is the height of a circle of radius a, not of the perigee.

The table of several spacecraft has no traces: its orbit column is a
short text. The test computes each tile again from its trace, for each
template (`tests/test_scenario_explainer.py`).

## Rules and parameters

Each rule is a named parameter, `explain.<name>`.

- `spacemissionstudio assumptions --area explain` lists the values in
  effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `explain.sso_tolerance_deg` | 0.1 | [deg] | How close to Sun-synchronous an orbit must be to be labelled so | SpaceMissionStudio's own choice (the code's reason above) |
| `explain.differential_drag_fraction` | 0.05 | [-] | The ballistic-coefficient difference that gives the differential-drag note | SpaceMissionStudio's own choice (no derivation recorded) |
| `explain.passive_safety_margin_m` | 1 | [m] | The closest approach at or below which a target is not passively safe | SpaceMissionStudio's own choice (no derivation recorded) |
| `explain.camera_axis_tolerance_deg` | 1 | [deg] | How far the pointing axis may be from the camera's boresight | SpaceMissionStudio's own choice (no derivation recorded) |

**Not parameters:**

- **The 0.5 per sample of the aliasing badge:** a flexing mode faster
  than half the sampling rate is aliased. That is Nyquist's limit, not a
  choice. When all arrays of the spacecraft follow the Sun, a plain note
  says so and there is no badge. Such arrays are there for their power,
  and a run of days cannot record every swing.

## The numerical settings of the mission sequence

None of these settings is a parameter. None sets a result that a project
would tune.

- **The delta-V convergence tolerance of Lambert's solver (1 m/s,
  Basilisk's `examples/scenarioLambertSolver.py`):**
  - Basilisk's `lambertValidator` compares the delta-V of successive
    solutions.
  - The app's mini-simulation gives the solver the same state at each
    tick, so the solutions always agree.
  - Thus the tolerance cannot change the transfer. Checked:
    `tests/test_lambert_transfer.py::test_the_convergence_tolerance_sets_no_result`
    gives the same delta-V at 1e-6, 1 and 100 m/s.
- **The cadence of the Lambert mini-simulation (30 s task, 2 ticks):**
  the example's cadence. It never propagates dynamics.
- **A start on an apsis (radial velocity below 1e-6 m/s):** a numerical
  zero. Rounding leaves about 1e-13 m/s at an apsis. One dynamics step
  changes the radial velocity by about 1 m/s in LEO.
- **Caps that stop a runaway sequence with an error:**
  - 10,000 iterations of a loop;
  - an event search of 10 times the run (at least a day);
  - the one-run limit of 100 days. One Basilisk run keeps time in
    nanoseconds and fails past about 104 days.
- **Cancel granularity:** the app runs a long propagate in about 60
  pieces, so **Cancel run** takes effect soon.

Some defaults are fields of a mission sequence command. Examples: a
Lambert transfer's 1000 m maximum distance from the target, and its 0 m
minimum orbit radius. Set them on the **Mission sequence** page of the
**Scenario** area.

## Checked against

- `tests/test_scenario_explainer.py`: the summary of every template, and
  of a half-edited scenario.
- `tests/test_config.py`: each parameter changes what Explain says. Each
  parameter at its default leaves the summary as it was.
- `tests/test_lambert_transfer.py`: the transfer reaches its target; the
  convergence tolerance sets no result.
