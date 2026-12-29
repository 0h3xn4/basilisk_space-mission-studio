# Reading a run's results

This page tells how SpaceMissionStudio turns the recorded series of a run
into the figures, events and status marks that you read:

- the headline figures (**Results › Overview**, **Results › Compare**,
  `run`);
- the events (the **Timeline** area, `events.csv`);
- the critical marks on the cards of **Results › Overview**;
- the badges of **Results › Dashboard**.

**Code:** `spacemissionstudio/engine/run_summary.py`, `engine/events.py`,
`gui/results_overview.py` and `gui/mission_dashboard_widget.py`.

**How to use them:** [Read the results](../user-manual/read-the-results.md).

Nothing here is simulated or estimated.

- The app reads each figure and event from what the run recorded.
- A figure or event shows only when the run recorded what it comes from.

## The run's own values

The app reads a run with the values that it was run with.

- It reads the parameters below, and `link.required_margin_db`
  ([RF link, data handling and power](link-data-and-power.md)), back from
  the provenance of the run (`configuration`).
- A run kept in the history and shown later is judged by its own rules,
  not by the configuration that is open now.
- A run without provenance uses the defaults.

## Headline figures

| Figure | Read from |
|---|---|
| Run length [h] | The last recorded sample |
| Delta-V [m/s] | The cumulative delta-V of the station-, GEO-, phasing-keeping, constant-thrust and ROE formation controllers, at the end |
| Propellant used [kg] | The drop of every recorded propellant mass (the controllers' tanks, the fuel tank) |
| Mean semi-major axis change [km] | The mean semi-major axis averaged over the last `sma_window_orbits` (1) orbits, minus its average over the first. None for a run shorter than two windows |
| Lowest link margin [dB] | The lowest margin while a station is in view |
| Lowest battery charge [W*h] | The battery's lowest stored energy |
| Passes, contact time [min] | The pass events below |
| Eclipses, eclipse time [min] | The eclipse events below |
| Data downlinked [Gbit] | The data-handling ledger, at the end |

**Results › Overview** also shows the orbit of each spacecraft after the
run length (`engine.run_summary.overview_figures`). **Results › Compare**,
`run --explain` and the golden files keep the figures above.

| Figure | Read from |
|---|---|
| Orbital period [min] | `2 pi sqrt(a^3 / mu)`, with `a` the median semi-major axis (the mean elements' when recorded, else the osculating ones) and `mu` the central body's GM, as for the semi-major axis change |
| Altitude [km] | The distance from the centre (`position_N`) less the central body's equatorial radius, a sphere: its mean when its lowest and highest agree to 0.1 km, else a lowest and a highest altitude. None around a body without one radius (a small body) |

**The mean semi-major axis change** averages over whole orbits.

- First-order mean elements still oscillate at the orbital period. Thus a
  difference of two single samples would include that oscillation.
- The period of the orbit comes from the median semi-major axis and the
  GM of the central body, as the run recorded it.

### How each figure was computed

Each figure has its trace (`engine.trace`). The summary writes it from the
values that it computed with:

- the equation, for example `da = (mean of a over the last window - mean
  of a over the first) / 1000`, with `window = N * 2 pi sqrt(a_med^3 /
  mu)`;
- each input, with its unit and source:
  - the series that it was read from (`last run:`), and which sample (its
    last, its first, or the time of the lowest value);
  - the parameter (`parameter: results.sma_window_orbits`);
  - or the constant;
- the values on the way:
  - the delta-V of each controller;
  - the mass of each tank at the start and at the end;
  - the passes and the contact time per station;
  - the umbra and penumbra eclipses.

The trace of the semi-major axis change also opens the trace of the mean
elements ([Environment data](environment-and-data.md#fixed-rules-and-why)).

The GM of the central body is the run's own GM when its provenance
recorded it. Else it is Basilisk's GM for the body that the frame of the
run is centred on, or the Earth's. The trace says which.

Where to see the traces:

- `run --explain` prints the figures and their traces after the run.
- In the app, click a card of **Results › Overview**. The **Trace**
  panel shows the trace of its figure.
- `tests/test_trace.py` computes each figure again from the inputs of its
  trace alone.

## A plot point and its series

Each value of a series has a trace (`engine.point_trace`). The trace
depends on how the series was made (`engine.lineage`):

| Series | The trace of one sample |
|---|---|
| Osculating elements (`<spacecraft>.orbit_elements.*`) | The element computed again from the recorded position and velocity at that sample, with Basilisk's `rv2elem` and the gravitational parameter of the run. The trace shows the distance, the speed, the energy, the angular momentum and the eccentricity. |
| Mean elements (`<spacecraft>.orbit_elements_mean.*`) | The same, then Basilisk's `clMeanOscMap` with the Earth's radius and J2. |
| Any other series | The recorded sample, its time and index, and the module and message that wrote it, or the function that computed it. |
| A time between two samples | The linear interpolation of the readout between the two samples. Each sample has its own trace. |

The lineage of a series names its producer: a Basilisk message, a
computation after the run, or a module of SpaceMissionStudio. It names
the module class and its tag, the message and field, the task and
priority, and the recording interval. It also names the scenario fields
and parameters that configure the module.

The whole series has a trace too (`point.series`): its number of
samples, its first and last sample, and where it was recorded, with its
lineage. A plot's **How was this series made?** button shows it.

## Events

An event is a contiguous set of samples in which a recorded series says
that the event is on. It starts midway between the last sample where it
is off and the first where it is on. It ends midway between the last
sample where it is on and the next where it is off. At an end of the
record it starts or ends on that end's sample. So a duration is not short
by a sample, and an event seen in one sample lasts one recording interval,
not 0 s. Results › Overview shows the resolution under Contact time and
Eclipse time, for example "each pass edge ±30 s": half the longest
interval between the samples.

- **Pass:** the `has_access` of a station is on. The detail gives the
  highest elevation.
- **Eclipse:** the illumination factor is below 1, so any shading counts.
  - It is **umbra** when its lowest sunlight is below
    `umbra_sunlight_fraction` (1 %).
  - Else it is **penumbra**, with its lowest sunlight.
- **Burn:** the burn flag of a station-keeping controller (east-west and
  north-south for GEO), or the burn state of a phasing or ROE formation
  controller. Each burn has the delta-V that it gave.
- **Thruster firing:** the on-time of a thruster is more than zero.
- **Mode:** comms pointing (ground station or Sun), and the drifts of the
  phasing and ROE controllers.
- **Downlink:** a window in which the link closes and data went down,
  with how much.
- **Close approach:** two spacecraft are nearer than
  `proximity_event_range_m` (1 km), once for each pair. The range is the
  distance between their positions, the same as Results › Relative
  Motion shows. A spacecraft recorded at other times is interpolated
  linearly onto the first one's samples. The detail gives the least
  range sampled.

### How each event was found

`events.trace_of(result, event)` gives the trace of an event
(`engine.trace`), from the run, when you ask for it:

- **The span:**
  - the series and its rule, for example `has_access != 0`,
    `illumination_factor < 1`, or `round(state) == 1` for a phasing burn;
  - the first and the last sample where the rule is true (`t_first`,
    `t_last`);
  - the samples on each side where it is false (`t_before`, `t_after`);
  - the start `t_start = (t_before + t_first) / 2` and the end
    `t_end = (t_last + t_after) / 2`.

  The event began between `t_before` and `t_first`, and ended between
  `t_last` and `t_after`. Each edge is known to within half a recording
  interval.
- **What it carries:**
  - the delta-V of a burn: the cumulative delta-V of the controller at
    the sample after the burn, less at the sample before it;
  - the data of a downlink: the data downlinked by the last sample of the
    window, less by the sample before it;
  - the highest elevation of a pass, at its sample;
  - the lowest sunlight of an eclipse at its sample, and umbra or
    penumbra against `umbra_sunlight_fraction`;
  - the least range of a close approach, with both positions at its
    sample.

The extraction and the trace use the same rules (`_BURN_SOURCES`,
`_MODE_SOURCES` and the `_on_*` functions).

- `tests/test_trace.py` finds every event of a run again, from its trace
  alone.
- In the app, select an event in the **Timeline** area and click **Show
  calculation**.

## How far apart two runs are

**Results › Compare › Trajectory** and `compare --trajectory` give the
position and the velocity of a spacecraft in a run less those in the base
run. Code: `engine/trajectory_difference.py`. Decisions: TD-1 to TD-6.

- **The axes** are those of the orbit in the base run. Radial points away
  from the central body, cross-track points along the angular momentum,
  and along-track completes them.
- **The velocity difference** is the inertial one, shown on these axes. A
  spacecraft that is 7 km ahead on the same circular orbit thus has a
  radial velocity difference of about 7.5 m/s.
- **The times** are the samples of the base run, matched by date. When the
  other run has different sample times, the app interpolates it. It uses the
  position and the velocity of the four nearest samples (Hermite
  polynomial of degree 7). For a low orbit with a sample each minute, the
  error is below 0.1 mm. A burn between these samples adds an error near
  the burn.
- **The spacecraft** are those with the same name. When each run has only
  one spacecraft, the names can differ.

Two runs with different central bodies are not compared. A CCSDS OEM file
(**Add ephemeris...**) compares as a run does. Its frame must be EME2000,
ICRF or GCRF.

The idea is from the ephemeris comparison of NASA's GMAT. The code is not
GMAT's.

## Critical marks

A card on **Results › Overview** is neutral unless the run crosses a limit
that the scenario or the project sets. A critical card shows an icon and
its words, and also a colour.

- **Link margin:** the lowest margin is below `link.required_margin_db`
  (0 dB): "Link margin below 0 dB".
- **Battery:** the lowest charge is at or below
  `battery_critical_fraction` (0) of the capacity of the battery.
  - At 0, this means an empty battery: "Battery empty".
  - With a depth-of-discharge limit of a project, for example 0.3, it
    reads "Battery at or below 30% of capacity".
  - The capacity is the scenario's capacity as run. Without it, only an
    empty battery is critical.

**Results › Dashboard** reads the moment under the time cursor:

- **Pointing:** "Converged" while the comms-pointing error is below
  `pointing_converged_deg` (5°), else "Slewing".
- **Link:** "Link OK" while the link closes by `link.required_margin_db`.
- **Battery:** the state of charge, as a share of the capacity from 0 to
  100 %. The net power is critical while it is negative.

## The run's warnings

The warnings of a run tell how to read its results. No warning changes
them. Each warning names its rule (`engine/findings.py`): what the rule
is, what it found against its limit, why it is important, and the
correction.

- The **Problems** panel lists the warnings of the run shown. Put the
  pointer on a warning to see its rule.
- `run --explain` and `lifetime --explain` print them.
- A saved run keeps them (`warning_rules` of `run.json`, beside the
  text).

| Warning | Rule | Given when | Limit |
|---|---|---|---|
| A re-entry, the run stopped | `run.reentry_stopped` | a spacecraft is below the run's re-entry altitude | `dynamics.reentry_altitude_km` ([Dynamics](dynamics-run-control.md)) |
| A re-entry in the recorded series | `run.reentry_after` | a recorded altitude is below it, the run not stopped | `dynamics.reentry_altitude_km` |
| Energy or angular momentum drifted | `run.energy_drift`, `run.momentum_drift` | a two-body-only run drifts by more than the tolerance | `dynamics.conservation_tolerance`, `dynamics.conservation_tolerance_fixed_step` |
| An impact on the Moon or Mercury | `run.surface_impact` | a recorded altitude is below the surface. They have no atmosphere, so nothing re-enters there | none |
| A small-body impact | `run.small_body_impact` | a spacecraft is inside the small body's shape | none |
| Propellant ran out | `run.propellant_depleted` | station keeping's propellant runs out | none |
| The space weather read | `space_weather.daily_forecast`, `space_weather.monthly_forecast`, `space_weather.msfc_prediction`, `space_weather.msfc_repeated` | the run reads a forecast, a prediction or MSFC's repeated months | `space_weather.msfc_repeat_months` for the repeat ([Environment data](environment-and-data.md)) |
| The Earth orientation | `earth_orientation.none`, `earth_orientation.not_covered`, `earth_orientation.predicted` | no IERS data, files that do not cover the run, or predicted values | none |
| The magnetic field model | `magnetic_field.wmm_validity` | the run is outside the WMM's 5 years | none |
| Above the atmosphere table | `run.above_atmosphere_table` | a drag spacecraft's perigee is above the tabular atmosphere's top | the table's top ([Environment data](environment-and-data.md)) |
| A facet the 3D model cannot shadow | `run.facet_shadowing_unmatched` | with facet shadowing, a facet named after no face of the model | none ([Facet shadowing](../user-manual/3d-model.md#facet-shadowing)) |
| The detumble's discrete step | `detumble.unstable_step` | the B-dot gain times the flight software step over the smallest inertia is 2 or more, or the start rate turns the body half a turn in one step | none ([B-dot detumble](detumble.md)) |
| A detumble that did not end | `detumble.not_ended` | the body rate never stayed below the limit for the hold time | `detumble.until_rate_deg_s`, `detumble.hold_s` |
| The dynamics step for arms and booms | `arms.step_too_large`, `arms.coarse_step` | the step is over 5 times the fastest motion of the joints, or over a tenth of a motor's period | none ([Arms and booms](arms-and-booms.md)) |
| A move that the run cuts off | `arms.late_move` | the last move of a joint ends after the run | none ([Arms and booms](arms-and-booms.md)) |
| The dynamics step for a docking | `docking.step_too_large` | the step is over 5 times the fastest motion of the joined ports | none ([Docking and separation](docking-and-separation.md)) |
| A docking that does not do what is set | `docking.late_release`, `docking.two_controls`, `docking.dispersion_unused` | a separation after the end of the run; both spacecraft control their attitude; a dispersion of a state that the port gives | none ([Docking and separation](docking-and-separation.md)) |
| A body that cannot shadow | `run.cannot_shadow` | a tracked body Basilisk's eclipse knows no radius for | none ([Dynamics](dynamics-run-control.md)) |
| A data file changed | `data.changed_since_install` | a file read is not the one installed (SHA-256) | none |
| The lifetime's look-ahead | `lifetime.space_weather_ends` | the real space-weather data ends before the horizon | none ([Orbital lifetime](lifetime.md)) |
| The lifetime's last step | `lifetime.ground_in_step` | the orbit reaches the ground within one decay step | none |
| The lifetime's tabular atmosphere | `lifetime.tabular_atmosphere` | the lifetime uses the tabular atmosphere | the table's top |

## Pointing errors measured from a run

**Attitude › Pointing budget** and `budgets --pointing --run N` measure the
performance errors of a pointing requirement from a run
(`engine.pointing_budget.measured_indices`; decisions PE-27 to PE-37).
The value stands beside the budget's value; it does not change the
budget.

**The series.** The angle of the attitude error that the flight
software sees, theta = 4 atan(|sigma_BR|) [deg]: `<sc>.plan.pointing_error_deg`
(a Mission Plan), else `<sc>.comms_pointing.pointing_error_deg`. A
spacecraft without one of them is "not measured". The degrees become
radians once, when the series is read.

**The value at the probability P** is the sample quantile. It is the
smallest value that at least P of the values do not exceed, with no
interpolation. Each sample has the same weight.

| Index | The values | Windows |
|---|---|---|
| Absolute | each sample's error | none: the whole series |
| Mean | each window's mean error | consecutive, of the observation period |
| Relative | each sample's distance from its window's mean | consecutive, of the stability time, else the observation period |

The windows start at the first sample. Each sample stands for the median
time between samples. A last window that the series does not cover in
full is left out. A run shorter than one window is "not measured".

**Assumptions and limits.**

- The whole series counts, slews included: a requirement's modes are
  power budget modes, and a run does not record them.
- The angle is that of the whole error. About one axis, or across the
  line of sight, the absolute and mean values are upper bounds. The
  relative value is not a bound: a change of direction at the same angle
  does not show.
- The angle is the flight software's view. With navigation errors it
  differs from the true error by the knowledge error.
- One run gives the temporal view. An ensemble or mixed requirement
  needs the runs of a Monte Carlo batch (below).
- Knowledge, drift and reproducibility are not measured.

### Pointing errors over a Monte Carlo batch

A batch of a scenario with a pointing budget keeps each run's attitude
error angle, per spacecraft, in its summary (decision PE-38). It keeps
it at the stride of the position samples, at most 2000 samples a run.
Added cases are kept at the same times. The same rules give each run's
values (absolute, mean or relative). The requirement's statistical
interpretation decides how the runs combine (PE-39):

| Interpretation | Value over the batch |
|---|---|
| Temporal | each run's own value at the probability; the batch shows the worst run |
| Ensemble | at each time, the value at the probability over the runs; the batch shows the largest over time |
| Mixed | every sample of every run together, the value at the probability |

- A crashed run counts as not meeting the requirement: as an error
  larger than any limit (PE-40). A run without the series is not judged.
- For a temporal requirement, k of the N runs judged exceed the limit.
  The upper bound on that share is Clopper-Pearson at the requirement's
  probability as confidence (PE-41).
- For an ensemble requirement, the runs are compared sample by sample,
  over the shortest run.
- The limits of one run carry over (PE-29, PE-36, decision PE-43).

## Rules and parameters

Each rule is a named parameter, `results.<name>`.

- `spacemissionstudio assumptions --area results` lists the values in
  effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `sma_window_orbits` | 1 | [orbit] | The averaging window of the mean semi-major axis change, at each end of the run | SpaceMissionStudio's own choice |
| `umbra_sunlight_fraction` | 0.01 | [-] | The lowest sunlight below which an eclipse is umbra | SpaceMissionStudio's own choice |
| `pointing_converged_deg` | 5 | [deg] | The dashboard's converged pointing error | SpaceMissionStudio's own choice |
| `battery_critical_fraction` | 0 | [-] | The share of capacity at or below which the overview marks the battery critical | SpaceMissionStudio's own choice |
| `proximity_event_range_m` | 1000 | [m] | The range below which two spacecraft make a close approach on the Timeline | SpaceMissionStudio's own choice (decision PX-11): the space station's approach ellipsoid is 1 km on its short axes |

## Assumptions

- A figure is only as fine as the recording interval of the run. A pass
  or an eclipse starts and ends midway between two recorded samples. So
  each edge is within half an interval of the truth.
- The battery limit is a reading of the result, not a constraint on the
  simulation: Basilisk's battery still runs down to 0.

## Checked against

- `tests/test_run_summary.py`: the figures against hand-built runs, with
  the semi-major axis averaging and a central body other than the Earth.
- `tests/test_events.py`: each kind of event against hand-built series.
- `tests/gui/test_results_overview.py` and
  `tests/gui/test_mission_dashboard_widget.py`: the marks and the badges.
- `tests/test_run_findings.py`: every warning of a run names its rule,
  and a saved run keeps it.
