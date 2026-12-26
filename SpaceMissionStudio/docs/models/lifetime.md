# Orbital lifetime

This page tells:

- when a spacecraft re-enters under drag;
- whether that meets the disposal rules;
- the delta-V that a station keeper spends to hold its orbit against drag.

**Code:** `spacemissionstudio/engine/lifetime.py`.

**How to use it:** [Lifetime and propellant budget](../user-manual/lifetime-and-budget.md).

## What it computes

A simulation of decades of decay, step by step, would take hours. Thus
the estimate follows the **mean elements** of the orbit, one
orbit-averaged drag step at a time:

1. **Drag, averaged over the orbit.** The app computes the drag
   acceleration at `ring_points` (16) points, spread evenly around the
   orbit in mean anomaly. Thus their mean is a time average.
   - The positions include the short-period terms of J2 (Basilisk's
     `clMeanOscMap`). Without them, the ring is several km below the real
     path.
   - Drag acts on the velocity relative to an atmosphere that turns with
     the Earth.

   ```
   a_drag = -1/2 * (Cd * A / m) * rho * |v_rel| * v_rel
   ```

2. **The change of the orbit.** Gauss's equations in vector form give the
   rates of the semi-major axis and of the eccentricity vector. J2 turns the node and the perigee at their secular
   rates.
3. **Steps.** A step is at most `max_step_s` (a day).
   - Near re-entry, a step loses at most `max_perigee_drop_fraction`
     (1 %) of the perigee height that is left.
   - Each step takes its rates half-way through the step. A plain step
     from the start lags the increasing density and decays about 2 % too
     slowly.
4. **Re-entry.** The perigee reaches `reentry_altitude_km` (120 km).
   Below that, an orbit lasts days at most. Without re-entry, the estimate
   stops at the horizon, or where the real space-weather data ends. It
   says which.

**Density** comes from the scenario's own model
(`space_weather.atmosphere_model`):

- NRLMSISE-00 (Basilisk's `msisAtmosphere`). The same space-weather file
  that a simulation uses drives it, at MSFC's prediction after the
  observations (at the percentile chosen).
- Jacchia-Roberts (`engine/jacchia_roberts.py`), from that same file. The
  Sun's direction comes from the Astronomical Almanac's formula.
- Basilisk's exponential model. It is far too thin above about 150 km,
  and the estimate says so.
- The tabular model: one published profile, interpolated linearly as
  Basilisk's `TabularAtmosphere` does. It has no solar activity, and the
  density is 0 above the top of the table. The estimate gives the warning
  `lifetime.tabular_atmosphere`
  ([Environment data](environment-and-data.md#the-atmosphere)).

**Area and drag coefficient:**

- With facets, the area is the tumbling average of the facets: the sum of
  the facet areas / 4, exact for a convex body.
- Without facets, it is the spacecraft's drag area.
- The drag coefficient is the one chosen: by default `default_drag_coeff`
  (2.2, AD10's end-of-life value), or the spacecraft's own.

**Disposal rules:** the lifetime meets a rule when the spacecraft
re-enters within the rule's years: `zero_debris_years` (5) and
`iadc_years` (25). A rule is "not known" when the estimate did not look
that far ahead.

**After a run, or with a deorbit burn:**

- From the end of a run, the estimate starts from the last state of the
  run, with the propellant that is left (`start_state`).
- The page **Orbit › Lifetime and disposal** lists that start before it estimates
  (`engine.chained_inputs.lifetime_inputs`, from the same `start_state`):
  - the time of the state;
  - the mean perigee, apogee and inclination;
  - the propellant that is left, each value with its source;
  - a caution when the scenario is different from the one that the run
    flew.
- You can edit the starting propellant before you estimate
  (`propellant_kg`). The source of the mass trace then reads "option:
  edited before computing".
- A deorbit burn is one retrograde burn at apogee. It lowers the perigee
  to the deorbit perigee, or as far as the propellant allows.

**Drag make-up** (for the propellant budget). This is the along-track
drag on the held orbit over the window. It is sampled every
`makeup_step_s` (6 hours), with the mass held constant. Compared with full five-year Basilisk
station-keeping runs, it is about 5 % low.

## Rules and parameters

Each rule is a named parameter, `lifetime.<name>`.

- `spacemissionstudio assumptions --area lifetime` lists the values in
  effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `reentry_altitude_km` | 120 | [km] | The perigee counted as re-entry | Common practice for orbit-averaged estimates |
| `ring_points` | 16 | [-] | The points the drag is averaged over at each step | SpaceMissionStudio's own choice: within 3 % of Basilisk decay runs |
| `max_step_s` | 86 400 | [s] | The longest step | SpaceMissionStudio's own choice: the space weather is daily |
| `max_perigee_drop_fraction` | 0.01 | [-] | The share of the remaining perigee height one step may lose | SpaceMissionStudio's own choice |
| `zero_debris_years` | 5 | [year] | The first disposal rule | ESA Zero Debris approach; FCC 5-year rule |
| `iadc_years` | 25 | [year] | The second disposal rule | IADC guidelines; ISO 24113 |
| `makeup_step_s` | 21 600 | [s] | The drag make-up's sampling step | SpaceMissionStudio's own choice |
| `default_drag_coeff` | 2.2 | [-] | The drag coefficient an estimate starts with (CLI `--drag-coeff`, the **End of Life** tab) | ESA AD10 Sec. 5.2 |
| `default_forecast_percentile` | 50 | [%] | The MSFC percentile an estimate starts with; one of 95, 50, 5 | ESA AD10 Sec. 5.9 |
| `default_horizon_years` | 30 | [year] | How far an estimate looks ahead unless told | SpaceMissionStudio's own choice: past the 25-year rule |
| `default_deorbit_perigee_km` | 250 | [km] | The deorbit perigee that the **End of Life** tab starts with | SpaceMissionStudio's own choice |

**Constants, not parameters:** the Earth's GM, equatorial radius, J2 and
rotation rate, from the one set ([Physical constants](constants.md)).

**Two re-entry altitudes, two criteria:**

- The 120 km of this page applies to the orbit-averaged perigee.
- A full simulation run stops at its own `dynamics.reentry_altitude_km`
  (100 km), on the simulated altitude.

## Assumptions

- Mean elements, orbit-averaged drag and J2 secular rates only. There are
  no short-period effects on the decay other than the ring's positions.
- Constant mass during the decay.
- Earth only.
- The decay starts from mean elements. At the critical inclinations
  (63.435 and 116.565 deg) and near the equator, these use the blended
  map of [Environment data](environment-and-data.md#fixed-rules-and-why).
- Sphere (cannonball) drag, or the tumbling average of the facets.
- No solar radiation pressure, third bodies or higher harmonics. They have
  a small effect on orbits that decay within decades.
- Earth rotation from GMST with UT1 = UTC.

## Checked against

`tests/test_lifetime.py` compares the estimate with full Basilisk decay
runs of the spacecraft of template 18. The re-entry date is within 3 %.
The density agrees with the simulation's own atmosphere model at the same
points.

## How each figure was computed

Each figure has its trace (`engine.trace`). The calculation writes it from
the values that it computed with:

- the mean orbit that the decay starts from;
- the mass, less the propellant of the deorbit burn;
- the ballistic coefficient, `B = Cd * A / m`;
- the deorbit burn, a retrograde burn at apogee (vis-viva);
- the lifetime, with the re-entry perigee, the atmosphere, the solar
  activity, the look-ahead and the step control;
- the verdict of each rule.

Each input says where it came from:

- `scenario:`, a field of the file;
- `parameter:`, at the value in effect;
- `constant:`;
- `last run:`, a series, after a run;
- `option:`, a setting of the analysis (`--drag-coeff`,
  `--forecast-percentile`, `--max-years`, `--deorbit-perigee-km`, or the
  fields of the **End of Life** tab);
- `trace:`, another figure.

Where to see the traces:

- `lifetime --explain` prints them.
- In the app, click **Show calculation** on the page **Orbit › Lifetime and disposal**.
  The **Trace** panel opens with the lifetime first.
- `tests/test_trace.py` computes each figure again from its trace, and
  runs the decay again from its traced inputs.

**When the orbit reaches the ground within a step:**

- A step is never shorter than an orbit.
- The atmosphere can be steeper than the step control allows for: the
  exponential one, or a large ballistic coefficient. Then the orbit can
  reach the ground within one step. The drag there makes the orbit computation
  diverge.
- The decay then ends in that step, re-entered, with the last perigee at
  0 km. A warning says that the re-entry time is known to within that
  step (`lifetime.ground_in_step`).

## Outputs and records

`spacemissionstudio lifetime` and the **End of Life** tab give:

- the re-entry date and the lifetime;
- the verdict of each rule;
- the mass at the start of the decay;
- the deorbit burn, if you asked for one.

`lifetime --out FILE.json` writes:

- the inputs;
- the drag used and the ballistic coefficient;
- the rules in effect, under their parameter names;
- the decay curve;
- the trace of each figure (`results.traces`);
- the warnings;
- the provenance, with the space-weather files read and the project
  configuration.
