# Operations planning: the method and the files

This page tells about the planner (requirement SRS-F-30):

- how it builds a plan;
- how the simulation flies the plan;
- how the app compares the two;
- which files it reads and writes.

- **How-to:** [Operations planning](../user-manual/operations.md).
- **Design and decisions (O-nn):**
  `docs/developer/operations-planning-design.md` and
  `docs/developer/operations-planning-decisions.md`.
- **Checks:** [the V&V record](../../compliance/validation/operations-vv.md).

Nothing in the planner changes the Basilisk framework. It uses Basilisk's
own modules: an orbit-only propagation, `groundLocation`, the equation of
`simpleSolarPanel`, the storage unit, the guidance modes and `C2EP`. It
adds two SpaceMissionStudio `SysModel`s, the plan executor.

## Time

- Inside, times are simulation seconds: TDB seconds since the epoch of
  the scenario, as everywhere in the app.
- In files, times are UTC with a `Z`, rounded to the millisecond, and
  converted with ERFA (leap seconds included).
- The files have the two forms (O-05).

## Geometry

The planner samples these values on a uniform grid of `geometry.step_s`
(10 s unless the section gives a different value; a tool convention):

- the position and the attitude references of each spacecraft;
- the Sun;
- the orientation of the Earth.

The grid starts at the start of the horizon. Its last sample is at or
before the end of the horizon (O-21). There are three sources:

| `geometry.source` | Trajectory | Earth orientation |
|---|---|---|
| `propagation` (default) | An orbit-only Basilisk run of the scenario's force model over the horizon | The run's: ITRF93 with the Earth orientation files, else IAU_EARTH |
| `run` | A finished run that covers the horizon | The run's |
| `analytic` | Mean elements with J2 secular rates (`cl_mean_osc_map`) | ERFA `c2t06a` (IAU 2006/2000A, with the IERS polar motion and UT1 - UTC when the files cover the horizon) |

The analytic source agrees with the propagation to about 7 km over a day.
ITRF93 and IAU_EARTH are different by about 10 km on the ground. That
moves an off-nadir angle by up to 1 deg (see Limitations).

## Opportunities

- **Target windows.** A window is a span where every limit of a target
  holds:
  - the off-nadir angle;
  - the elevation of the spacecraft, seen from the target;
  - the elevation of the Sun at the target;
  - the validity span.

  The edges are interpolated linearly between samples. A polygon is
  sampled at cell centres (`cell_km`). The coverage of a window is the
  share of cells inside the footprint of the instrument
  (`detector.field_of_view_deg`). Its ground sample distance comes from
  the pixel pitch and the focal length of the detector.
- **Passes.** A pass is a span where a station sees the spacecraft above
  its minimum elevation and its azimuth mask.
  - The elevation of the mask is interpolated by azimuth, and wraps at
    360 deg.
  - The peak comes from a parabola through the three samples around it.
  - The predicted link margin at the lowest and the highest elevation
    comes from the app's link budget.
- **Eclipses:** a cylindrical shadow.

## Attitude and slews

The planner computes the attitude of each pointing mode in the same way
as the guidance that the executor flies (O-09). The modes:
`sunSafePoint` (`sun`), `hillPoint` (`nadir`), `locationPointing`
(`target`, `station`) and `inertial3D` (`inertial`). A pointed axis turns by the smallest rotation.

The duration of a slew comes from a model of the attitude controller
(O-08): the closed-loop MRP PD response `I θ'' = -K tan(θ/4) - P θ'`.

- The model uses the largest principal inertia, the controller's K and
  P, and the torque and momentum limits of the wheels about the weakest
  axis.
- The slew is done when the angle settles within half of
  `results.pointing_converged_deg` (2.5 deg).
- Half the threshold is a margin: the one-axis model ignores the
  three-axis coupling and a moving target (O-25).
- With `agility.source: limits`, the model is a bang-coast-bang profile
  of a given rate and acceleration (Wie).

## Resources

The energy is the equation of the power budget:

`S A η cos θ f_sun - loads`

- θ comes from the planned attitude. The energy is integrated, with
  clipping at 0 and at the capacity.
- Each solar array that makes power adds its own `S A η cos θ f_sun`. A
  fixed array faces where it is mounted. A Sun-tracking array turns as
  near to the Sun as its axes allow. The planner leaves out the time that
  a drive needs to turn, its end stops and the flexing.
- The loads are the bus idle power, the power of the activity, and the
  power of the instruments and the transmitter while they are on. The
  array drives take their power all the time.

The memory increases with the data rate of each instrument while the
instrument is on (always-on instruments all the time).

- During a contact, it drains at the data rate of the link while the
  predicted margin closes.
- It is clipped at 0 and at the capacity. Data above the capacity is lost.

Each value is the state at the end of its step. The plan file labels it
with that time (O-26).

### How each resource figure was computed

`operations.traces` gives the Plan page's resource figures their
traces. It builds them from the plan itself, so a plan read from its
file has the same traces.

- **Activities and contacts:** the count of the plan's activities of
  each kind, each one an input.
- **Contact time:** the sum of the contacts' durations, in minutes.
- **Lowest state of charge, most memory, data lost and downlinked:** the
  values of the energy and memory model above, on the planner's grid.
  The traces also give the battery's and the storage's capacities.
- **The state of charge and the memory at a time:**
  `y = k (y_0 + (t - t_0) / (t_1 - t_0) (y_1 - y_0))` between the plan's
  two samples around the time.
- **Time to the next activity:** `dt = (t_a - t) / 60`.

`tests/test_operations_traces.py` computes each figure again from its
trace.

## The scheduler

A deterministic, priority-driven constructive pass (O-10; Wolfe and
Sorensen 2000; Lemaître et al. 2002), then an optional seeded
improvement:

1. Place the locked activities, the fixed maneuvers and the exclusions.
2. Place the contacts: the passes in time order.
   - When several spacecraft want a pass (contention), the lower
     `contact_priority` wins. Then the spacecraft with the least contact
     time so far wins (O-12).
   - A contact takes the pass, less the setup and handover times of the
     station. It does so while the station has capacity and the
     spacecraft is free.
3. Place the requests (acquisitions, calibrations, momentum management,
   user activities). Their order is priority, then fewest opportunities,
   then earliest deadline, then name.
   - For each request, the scheduler tries its opportunities from the
     best (the smallest off-nadir angle) down. It takes the first that
     keeps every hard constraint.
   - A request that collides with exactly one contact can shorten it,
     down to the `min_duration_s` of the contact type (O-21).
4. After each insertion, evaluate the energy and the memory
   incrementally from the time of the insertion. Undo an insertion that
   breaks a limit.

**Hard constraints:**

- the planned floor of the battery (`min_soc`) and the memory capacity,
  checked sample by sample;
- one pointing at a time, with the slew between activities;
- the capacity of the station, with its setup and handover times;
- the activity limits per orbit and per day, and the contact time per
  day;
- exclusion windows and outages;
- star-tracker exclusion: at least one tracker clear of the Sun, the
  Earth's limb (with its atmosphere) and the Moon.

**Reasons (O-13).** For a request that it could not place, the planner
records one reason for each chance tried. It reports the most frequent
reason. The reasons:

- `no_opportunity`
- `outside_validity`
- `too_short`
- `lost_pass`
- `exclusion`
- `conflict`
- `slew`
- `station_busy`
- `per_orbit`
- `per_day`
- `star_tracker`
- `battery`
- `memory`

**Score (O-11).** The default is lexicographic. First come the
acquisitions placed at priority 1, then at priority 2, and so on. Then
comes a quality term:

`-Σ (w_off_nadir η/η_max + w_gsd GSD/GSD_max + w_early (t - t_start)/horizon) - w_slew Σ slew time / horizon`

- The sum is over the acquisitions. The same term, for one acquisition,
  orders the candidates of a request.
- With `objective: weighted`, `Σ priority_weight[p] · count[p]` replaces
  the lexicographic part.
- The defaults of the weights (off-nadir 1, the others 0) are
  conventions of this tool.

**Improvement.** A large-neighbourhood search, for
`improvement_iterations` steps, seeded with `scheduler.seed`:

1. Take one to three unlocked activities out, at random.
2. Place every request that is not held.
3. Keep the result only when the score is better.

The same inputs and seed give the same plan.

## The plan and the Mission Sequence

A plan is a layer of its own. The app does not compile it into Mission
Sequence commands (O-02).

- The Mission Sequence is an imperative program over one run.
- A plan is declarative and in UTC. It holds activities per spacecraft,
  and the app checks it against the resources before any run. A module
  inside the run flies it.

The two meet at maneuvers. The maneuvers of the Mission Sequence are
planning events that the scheduler works around. When the scenario has
no sequence, the planned maneuvers become a generated sequence (O-16).
It propagates to the burn, burns, and propagates to the end of the plan.

## Flying the plan

- `PlanWriter` (priority 60) writes, at every step, the mode and the
  device commands of the activity in force.
- `PlanArbitrator` passes the guidance of that mode to the controller
  (O-14).
- The app switches the instruments and the transmitter through
  Basilisk's `DeviceCmdMsg` (the data nodes) and `DeviceStatusMsg` (their
  power sinks; O-15).

Contingency rules act inside the run:

- below `safe_mode_soc`: Sun pointing and the instruments off, until the
  state of charge is above `recover_soc` again;
- above `memory_fraction` of the memory: the run drops the acquisitions of
  priority `drop_priority` or lower.

The run records `<spacecraft>.plan.mode`, `.activity`,
`.pointing_error_deg` and `.contingency`. A scenario run without a plan
builds no executor and does not change.

## Verification

The app compares the flight with the plan where the run flew. The default
tolerances are conventions (O-19). You can change them in
`verification`:

| Check | Default |
|---|---|
| Pointing error at each activity's start | `results.pointing_converged_deg` (5 deg) |
| State of charge | 5 percentage points |
| Memory | 2 % of the capacity |
| A target's off-nadir angle | 1 deg |
| The Sun's elevation at a target | 0.5 deg |

## What-if, replanning, robustness, comparison

- **What-if events** change a copy of the inputs:
  - `lost_pass`;
  - `station_outage`;
  - `instrument_outage`;
  - `extra_request` (a target or request kept `enabled: false`);
  - `delayed_maneuver`.
- **Replanning from T** keeps, with their ids, the activities that start
  more than 1 ms before T (O-22). It counts what they did as done, and
  places nothing new before T.
- **Robustness** draws, per run (`numpy.random.default_rng(seed)`):
  - lost passes;
  - a normal offset on every link margin;
  - a uniform factor on every slew time;
  - an initial state of charge.

  It checks the plan again, activity by activity, or plans again. The
  batch is a Monte Carlo batch of kind `operations` (O-18).
- **Comparison** lists, per request, whether each plan holds it. Per
  spacecraft, it gives the activities, the contact time, the lowest state
  of charge, the data lost and the score.

## The plan file

`spacemissionstudio-plan`, version 1, JSON:

| Key | Content |
|---|---|
| `format`, `version` | `"spacemissionstudio-plan"`, `1` |
| `epoch_utc`, `start_s`, `end_s`, `start_utc`, `end_utc` | The scenario's epoch and the horizon |
| `activities` | Each: `id`, `spacecraft`, `type`, `kind`, `start_s`, `end_s`, `start_utc`, `end_utc`, `setup_s`, `teardown_s`, `pointing`, `target`, `station`, `request`, `priority`, `locked`, `predicted` (off-nadir, elevation, Sun elevation, range, GSD, coverage, slew angle and time, the pointing start, link margins, downlink capacity) |
| `unscheduled` | Each: `request`, `spacecraft`, `kind`, `priority`, `reason`, `counts` (per reason), `needed`, `placed` |
| `score` | `objective`, `value` |
| `provenance` | Tool and version, scenario name and SHA-256, creation time, geometry source and step, seed, iterations, objective, weights, slew models, times per stage, a replan's origin and what-if events, and `"note": "a planning product: not a flight command load"` |
| `resources` | Per spacecraft: `time_s` (each the end of its step), `soc`, `memory_bit` (every 60 s or the step), `min_soc`, `max_memory_bit`, `lost_bit`, `downlinked_bit`, `capacity_wh`, `capacity_bit` |
| `contention` | Each contested pass: `station`, `aos_utc`, `wanted_by`, `served` |
| `notes` | What the planner noted (a locked activity that breaks a limit, a slew without time) |

## The activity timeline

`activities.json` (`spacemissionstudio-activities`, version 1) has:

- `provenance`;
- `horizon`;
- `activities`: each with the fields of the plan file, as UTC, and
  `predicted`;
- `unscheduled`: with the text of the reason.

`activities.csv` has the same columns, one row per activity, and a
`.provenance.json` beside it.

## The command schedule

`commands.json` (`spacemissionstudio-command-schedule`, version 1) holds
`provenance`, `terminology` and `requests`, in release order.

Each request has these fields:

- `release_time_utc`;
- `spacecraft`;
- `command`;
- `arguments`;
- `activity`.

The commands are:

- `SET_POINTING` (`mode`, and `target` or `station`);
- `INSTRUMENT_ON`, `INSTRUMENT_OFF` (`instrument`);
- `TRANSMITTER_ON`, `TRANSMITTER_OFF` (`station`);
- `LOAD_ON`, `LOAD_OFF` (`power_w`);
- `MANEUVER` (`delta_v_m_s`, `frame`).

The terms follow the time-based scheduling service of the Packet
Utilization Standard (ECSS-E-ST-70-41C, service 11): time-tagged requests
with a release time.

- They are not telecommands. The app writes no packet, binary format or
  database (XTCE, SCOS, YAMCS).
- `commands.csv` has the same rows.

## Other products

| File | Standard and content |
|---|---|
| `passes.csv` | Every pass: station, spacecraft, AOS, LOS, duration, highest elevation and its time, predicted margins, the contact planned on it |
| `passes.ics` | iCalendar (RFC 5545): one event per contact, with UID, DTSTAMP, UTC times, folded lines and the provenance in `X-` properties |
| `pointing.csv` | Each contact's azimuth, elevation and range from its station |
| `<spacecraft>.oem` | CCSDS OEM (502.0-B-3), the planned trajectory, written by the app's OEM writer |
| `<spacecraft>.aem` | CCSDS AEM 2.0 (504.0-B-2): `REF_FRAME_A` EME2000, `REF_FRAME_B` SC_BODY_1, quaternions `Q1 Q2 Q3 QC` (scalar last) of the rotation from A to B, stated in a `COMMENT` (O-20) |
| `report.md` | The plan in words, and its verification when there is one |
