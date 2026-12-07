# Dynamics: integration and run control

This page tells how the app integrates a run and watches it while it
runs:

- the error tolerances of the integrator;
- the checks for re-entry;
- the bodies that shadow a spacecraft from the Sun;
- the energy and momentum check of two-body runs.

**Code:** `spacemissionstudio/engine/service.py`, `engine/results.py`,
`engine/shadows.py`.

**How to set the integrator and the step:** the User Manual, section 6
(the **Scenario** area), **Environment**.

The models themselves are Basilisk's: gravity, drag, solar radiation
pressure, third bodies and the rest. The transparency audit's Appendix A
lists their settings and constants. SpaceMissionStudio's own calculations
use one set of physical constants, Basilisk's set
([Physical constants](constants.md)).

## Integration

The scenario chooses the integrator (`sim_settings.integrator`) and the
dynamics step (`sim_settings.dynamics_task_rate_s`). The integrators are
Basilisk's:

- **Euler (`euler`) and RK2 (`rk2`)** take one fixed step per dynamics
  step.
- **RKF45 (`rkf45`) and RKF78 (`rkf78`, the default)** are adaptive. They
  split a dynamics step until the estimated error of every state is
  within

      absolute + relative * |state|

  with `integrator_relative_tolerance` (1e-10) and
  `integrator_absolute_tolerance` (1e-8, in the state's own unit: m, m/s,
  rad, ...).

**Why 1e-10:**

- Basilisk's own default relative tolerance, 1e-4, lets a long step pass
  unsplit. With it, a one-day two-body run at a 300 s step was 384 m off
  Kepler's solution. At 1e-10 it is 11 m off (audit E3).
- Above a 60 s step, the remaining error comes from what the run refreshes
  only once per step. Thus Explain and `validate` give a warning there.
- Steps of 30 s or less, which every template uses, met the Basilisk
  default in one step already. Thus 28 of the 31 templates of 2.0.0 gave
  the same results to the last digit with the new tolerance.
- The three templates that fire attitude thrusters (11, 12, 17) changed.
  Their 20 to 40 ms pulses fall inside a 0.5 to 1 s step, and the
  Basilisk default stepped over most of them. Template 17's fuel tank
  drains about 14 g, not 0.3 g.

The run's `provenance.json` records the tolerances that it used
(`integrator_relative_tolerance`, `integrator_absolute_tolerance`).

## Re-entry

The app runs a run with drag in chunks. Between the chunks, it checks the
altitude of each spacecraft:

- every `reentry_check_s` (6 h) while every perigee is high;
- every `reentry_near_check_s` (300 s) when a perigee is below
  `reentry_near_perigee_km` (200 km).

When a spacecraft is below `reentry_altitude_km` (100 km), the run stops
there and says so. The re-entry time is known to within one check.

- **Why the run stops:** an integration on through the atmosphere would
  give non-physical results and could lose the whole run.
- **The chunks do not change the trajectory:** Basilisk integrates the
  same steps in both cases.

This is the criterion of the run, on the simulated altitude. The
criterion of the lifetime estimate is different: the orbit-averaged
perigee reaches `lifetime.reentry_altitude_km` (120 km). From there, an
orbit lasts days at most ([Physical constants](constants.md), "The
re-entry altitudes").

## Shadows: `shadowing_bodies`

This choice sets which bodies shadow a spacecraft from the Sun. Thus it
sets the spacecraft's sunlight (`<spacecraft>.eclipse.illumination_factor`).
These use the sunlight:

- the eclipse events;
- the solar panels and solar radiation pressure;
- the sun sensors and the thermal sensors;
- the eclipse-gated thrusters.

`dynamics.shadowing_bodies` chooses the model by name
([Selectable models](README.md#selectable-models)):

```yaml
parameters:
  dynamics.shadowing_bodies: tracked_bodies   # [-] or central_body (default)
```

- **The central body** (`central_body`, the default). One Basilisk
  eclipse module with the central body. This is the model that the app
  used before it had the choice.
  - In a heliocentric run, that one module has every tracked body but the
    Sun, and takes the shadow of the body nearest the spacecraft.
  - Thus no other body shadows an Earth orbiter: there is no lunar
    eclipse.
  - Checked against `tests/test_shadows.py`: a spacecraft in the Moon's
    umbra is lit.
- **Every tracked body** (`tracked_bodies`). The module of the central
  body, and one more eclipse module for each other tracked body but the
  Sun, each with that one body.
  - One module with several bodies takes only the shadow of the nearest
    body: around the Earth, always the Earth's shadow.
  - A spacecraft's sunlight is the product of the fractions that each
    body leaves.
  - Checked against `tests/test_shadows.py`: a spacecraft 20 000 km
    behind the Moon, away from the Sun, is in its umbra throughout
    (sunlight 0).

**Assumptions of the two models:** the bodies are spheres of their
equatorial radius. The umbra and the penumbra are conical, and a partial
shadow is the overlap with the Sun's disk (Basilisk's eclipse module,
`src/simulation/environment/eclipse`).

**Assumptions and limits of every tracked body:**

- Two bodies that shade the Sun at the same time are combined as
  independent: the product of their fractions. The result is exact when
  no more than one body shades.
- A tracked body whose radius Basilisk's eclipse does not know by name
  cannot shadow. That is a small body other than the central one. The
  run gives a warning. The bodies it knows: Mercury, Venus, the Earth,
  the Moon, Mars (and its barycenter), Jupiter's barycenter, Saturn,
  Uranus, Neptune.
- Each extra body adds one Basilisk module, and one Python module per
  spacecraft: the run is slower.

A run with every tracked body records `models` in its provenance. The
record holds the model, its method and references, the bodies that
shadow, and the bodies that cannot. A run with the default records no
`models`.

## The conservation check

A spacecraft whose run is two-body only conserves its energy and angular
momentum exactly. Two-body only means:

- no perturbation;
- no thrust;
- a point-mass central body.

The check takes the specific orbital energy and the angular momentum at
each sample. When one of them drifts from its first value by more than
`conservation_tolerance` (1 %), the run gives a warning.

- The check finds a numerical blow-up, for example a step that is too
  long.
- It is not a grade of the integrator's accuracy, which is much finer.

## Rules and parameters

Each rule is a named parameter, `dynamics.<name>`.

- `spacemissionstudio assumptions --area dynamics` lists the values in
  effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `integrator_relative_tolerance` | 1e-10 | [-] | The adaptive integrators' relative tolerance | SpaceMissionStudio's own choice (audit E3) |
| `integrator_absolute_tolerance` | 1e-8 | [m, m/s, rad] | Their absolute tolerance, one value for every state | Basilisk's default |
| `reentry_altitude_km` | 100 | [km] | The altitude below which a run counts a spacecraft as re-entered | SpaceMissionStudio's own choice |
| `shadowing_bodies` | `central_body` | [-] | The bodies that shadow a spacecraft from the Sun (above) | SpaceMissionStudio's own choice |
| `reentry_check_s` | 21 600 | [s] | The re-entry check's interval while perigees are high | SpaceMissionStudio's own choice |
| `reentry_near_perigee_km` | 200 | [km] | The perigee below which the checks come often | SpaceMissionStudio's own choice |
| `reentry_near_check_s` | 300 | [s] | The re-entry check's interval near re-entry: the precision of the re-entry time | SpaceMissionStudio's own choice |
| `conservation_tolerance` | 0.01 | [-] | The energy and momentum drift a two-body run warns at | SpaceMissionStudio's own choice |

**Not parameters:**

- **The physical constants** ([Physical constants](constants.md)).
- **The segment length of runs over 100 days** (90 days): Basilisk's
  clock holds about 104 days, and the segments must fit in it.
- **The order of the modules in a step:** what each module reads sets
  the order.

## Assumptions

- One absolute tolerance for every state, whatever its unit.
- The re-entry check uses the geocentric altitude above the equatorial
  radius of the central body.

## Checked against

- `tests/test_two_body_validation.py`: a one-day run at a 300 s step
  within 50 m of Kepler's solution, and the tolerances in its provenance.
- `tests/test_config.py`: each parameter changes what it controls.
