# Orbit control: station keeping, phasing and GEO station keeping

This page tells how the orbit controllers of the run decide when to fire:

- altitude station keeping;
- the firing model of the thruster, shared by station keeping and
  phasing;
- phasing keeping, which holds a follower at its along-track separation
  from a chief;
- GEO station keeping, which holds a longitude box and an inclination
  limit.

**Code:** `spacemissionstudio/engine/orbit_maintenance.py`,
`engine/geo_station_keeping.py`.

- The scenario sets the targets, thrust, specific impulse and propellant
  of each controller (`station_keeping`, `phasing_keeping`,
  `geo_station_keeping`).
- The parameters below are the rules inside the controllers.
- The guidance of the ROE formation controller has its own page:
  [ROE formation guidance](roe-formation.md).

The controllers apply their thrust as an ideal inertial force through
Basilisk's `extForceTorque`.

- Each controller tracks its propellant with the rocket equation. g0 is
  the standard 9.80665 m/s^2 ([Physical constants](constants.md)).
- It feeds the mass back into the simulation at every step.

## Altitude station keeping

The controller keeps the orbit-averaged altitude (a boxcar over one
orbital period) no more than `deadband_km` below `target_altitude_km`.

- When the average falls below that, a reboost along the velocity
  starts.
- The reboost ends when the average is back at the target.
- With an `eclipse_sunlit_threshold`, thrust is allowed only while the
  illumination is above it, as for a solar-electric bus.

## The firing model

One physical thruster serves station keeping and phasing:

- **Minimum on-time** (`min_on_time_s`): a firing lasts at least this
  long. A burn that needs less than one minimum firing is rounded up to
  one firing if it needs at least `min_impulse_skip_fraction` (0.5) of
  it. Else the controller skips it.
- **Eccentricity-neutral burns** (`eccentricity_neutral_burns`):
  - Tangential thrust at argument of latitude u changes the eccentricity
    vector by about (2 dv / v)(cos u, sin u).
  - Eclipse gating cuts the same arc out of every orbit. Thus a reboost
    over many orbits would add eccentricity.
  - With this setting on, a new firing starts only while the accumulated
    change of the maneuver stays within the larger of:
    - 4 a / (v n), the circle that continuous thrust traces in one orbit;
    - `eccentricity_gate_factor` (2.5) times 2 a t / v, twice the change
      that one firing of duration t makes.

  Here a is the acceleration of the thrust, v the speed and n the mean
  motion.

## Phasing keeping

The controller holds the along-track phase of the follower from its
chief within `tolerance_fraction` of the target separation. A correction
raises or lowers the orbit of the follower by

    delta_a = error * a / (1.5 n T)

so that it drifts back over `correction_window_days` (T). Then the
correction restores the semi-major axis. Two rules guard it:

- **Divergence.** After `phasing_non_convergent_cycles` (2) full
  correction cycles in a row that end outside the tolerance, the
  controller suspends the corrections.
  - More burns would spend propellant on a correction that does not
    converge.
  - The usual cause: the orbit of the follower is too far from the
    near-circular orbit that the drift law assumes.
  - A new target in the separation schedule starts again from the
    beginning.
- **Trim.** The controller trims a difference of the two one-orbit-mean
  semi-major axes that is larger than `relative_sma_trim_m` (25 m), on its
  own, whatever the phase error.
  - This catches, for example, a reboost that only one spacecraft made.
  - The same value decides when a correction finer than one minimum
    firing is flown as one firing out and one back.

## GEO station keeping

The controller measures the longitude and the inclination in the Earth's
rotating frame, from the SPICE state of the central body.

**East-west.** The controller fits the last sidereal day of longitude
samples with a line plus the daily libration. It fits again every
`fit_interval_s` (600 s), which gives the longitude and the drift rate.
When the satellite leaves its box and moves outward:

- If the Earth's triaxiality accelerates it outward, a burn sends it back
  across the box, on a parabola whose apex is at the far edge.
- If the triaxiality already pulls it back, a burn stops the drift only
  in one case. That is when the satellite would otherwise go more than
  `drift_stop_fraction` (0.25) of the deadband further out.

The longitude acceleration is

    lambda_ddot = 18 omega^2 J22 (R / a)^2 sin(2 (lambda - lambda22))

with the Earth's J22 and lambda22 from the GGM03S field that the run loads
([Physical constants](constants.md)). A tangential delta-V changes the
drift rate by -3 dv / a.

**North-south.** When the inclination passes `inclination_max_deg`, a
burn centred on the next node brings it down to
`inclination_reset_fraction` (0.25) of the limit.

- The burn spans at most `max_half_arc_deg` (60 deg) on each side of the
  node. The controller flies the rest at later nodes.
- A burn that delivered at least `ns_completion_fraction` (0.9) of its
  delta-V ends the maneuver.
- The burns are not eclipse-gated: GEO station-keeping thrusters are
  usually chemical.

## Rules and parameters

Each rule is a named parameter: `orbit_control.<name>` or
`geo_station_keeping.<name>`.

- `spacemissionstudio assumptions --area orbit_control` (or `--area
  geo_station_keeping`) lists the values in effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `orbit_control.eccentricity_gate_factor` | 2.5 | [-] | How much eccentricity change a new firing may add, in single firings' worth | SpaceMissionStudio's own choice (no derivation recorded) |
| `orbit_control.min_impulse_skip_fraction` | 0.5 | [-] | The fraction of a minimum firing a burn must need to be fired rather than skipped | SpaceMissionStudio's own choice |
| `orbit_control.phasing_non_convergent_cycles` | 2 | [-] | Cycles ending outside the tolerance before phasing suspends itself | SpaceMissionStudio's own choice |
| `orbit_control.relative_sma_trim_m` | 25 | [m] | The relative semi-major axis phasing trims on its own | SpaceMissionStudio's own choice |
| `geo_station_keeping.max_half_arc_deg` | 60 | [deg] | The longest north-south burn arc each side of a node | SpaceMissionStudio's own choice |
| `geo_station_keeping.inclination_reset_fraction` | 0.25 | [-] | The inclination a north-south maneuver aims for, as a fraction of the limit | SpaceMissionStudio's own choice (no derivation recorded) |
| `geo_station_keeping.fit_interval_s` | 600 | [s] | How often the east-west drift fit is redone | SpaceMissionStudio's own choice |
| `geo_station_keeping.drift_stop_fraction` | 0.25 | [-] | The overshoot, as a fraction of the deadband, that a drift-stopping burn prevents | SpaceMissionStudio's own choice |
| `geo_station_keeping.ns_completion_fraction` | 0.9 | [-] | The fraction of its delta-V that ends a north-south maneuver | SpaceMissionStudio's own choice |

**Not parameters:**

- **The physical constants**, with the Earth's J22 and lambda22
  ([Physical constants](constants.md)).
- **The empty-tank floor** (1e-9 kg): below it, the thrust stops and the
  run gives one warning. It is a numerical zero, not a rule.
- **The one-orbit smoothing window:** the average over one orbit removes
  the oscillation of the orbit itself. The laws of the controllers assume
  this.

## Assumptions

- The thrust is an ideal inertial force. The spacecraft does not slew to
  point its thruster, and an orbit-only run has no attitude.
- The drift law of phasing is linear and near-circular.
- GEO station keeping plans with the triaxiality term only. The Sun and
  the Moon act on the orbit in the run, not in the plan.

## Checked against

- `tests/test_orbit_maintenance.py` and `tests/test_geo_station_keeping.py`:
  the decisions of the controllers, the divergence guard, the drift fit,
  the stable and unstable longitudes.
- `tests/test_constants.py`: J22 and lambda22 against the GGM03S file.
- `tests/test_config.py`: each parameter changes what it controls, and
  the run gives each controller its scenario.
