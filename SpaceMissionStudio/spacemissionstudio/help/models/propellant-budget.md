# Propellant budget

The delta-V and propellant budget of one spacecraft. It follows ESA's
guideline AD10, "Guidelines for the computation of the Delta-V and
Propellant Mass budgets" (EOP-FM/2024-07-177, issue 3.0). The section
numbers below are AD10's.

- **Code:** `spacemissionstudio/engine/propellant_budget.py`.
- **In the app:** the inputs are on **Scenario › Spacecraft ›
  Orbit control and propulsion**. The budget is on **Orbit › Delta-V and propellant**.
- **How to use it:** [Lifetime and propellant budget](../user-manual/lifetime-and-budget.md).

## What it computes

The budget follows the three phases of the mission. Each contributor
gives a delta-V, a propellant mass or both:

| Phase | Contributors |
|---|---|
| Beginning of life | Launcher injection errors (in-plane, out-of-plane, RAAN), orbit acquisition |
| Operations | Orbit transfers, in- and out-of-plane orbit control, collision avoidance, formation keeping, thruster attitude control, Hall thruster ignitions |
| End of life | Clearance, disposal (uncontrolled re-entry, controlled re-entry or GEO graveyard) |
| Propellant | Residual, loading uncertainty and gauging |

**Propellant of a burn** (Secs. 6.1.3, 6.2.7, 6.3.4): the rocket equation
from the mass before the burn,

    m_prop = m * (1 - exp(-dV / Ve)),   Ve = eta * Isp * g0

- `eta` is the thruster efficiency (Sec. 5.11: `cos(thrust angle) *
  cos(misalignment) * plume efficiency * modulation efficiency`).
- `g0 = 9.80665 m/s^2`.
- The contributors are taken in the order of the table, each from the
  mass that the contributors before it left.

**Iteration** (Sec. 6.5): the mass at the beginning of life is the dry
mass plus the propellant total, which is not known yet.

- The budget starts from the tank capacity (or zero).
- It repeats until the total changes by less than `convergence_kg`
  (0.1 kg), at most `max_iterations` (50) times.

**Dry mass** (Sec. 5.10): the dry mass entered, plus the system margin
(`propellant_budget.system_margin_fraction` in the scenario, 15 %), unless
the dry mass already includes one.

## How each contributor is found

- **Entered** (`input`): the value given in the `propellant_budget` block
  of the scenario.
- **From the last run** (`last run`; Sec. 6.2.7, "via simulation"): the
  in- and out-of-plane control and the formation keeping as flown.
  - When a run is shorter than the mission by more than
    `scaled_run_ratio` (1.05), the budget scales it up to the mission
    (`last run, scaled`), with a note.
  - **Orbit › Delta-V and propellant** lists what the last run gives before it
    computes (`engine.chained_inputs.budget_inputs`, from the same
    `run_contributors`). The list holds the length of the run, its scale
    to the mission, and each contributor flown with its source.
  - It gives a caution when the scenario is different from the one that
    the run flew.
- **Estimated** (`estimated`): without a run, the in-plane control of a
  LEO station keeper is the drag make-up of its held orbit over the
  mission (`engine.lifetime.drag_makeup`).
  - It uses MSFC's `operations_percentile` (95th) and the drag
    coefficient of the spacecraft.
  - Compared with full five-year station-keeping runs, it is about 5 %
    low. The note says so.
- **Computed** (`computed`):
  - injection errors: the larger of the semi-major-axis and
    eccentricity-vector corrections, and the inclination change
    (Sec. 6.1.1);
  - a collision avoidance: `cam_sma_change_m` (100 m) up and back, on a
    circular orbit at the operational semi-major axis (Sec. 6.2.4);
  - clearance: the semi-major axis lowered by the drop entered
    (Sec. 6.3.2);
  - an uncontrolled re-entry: an apogee burn lowers the perigee. It
    lowers it until the lifetime of the orbit from the end of the mission
    is `disposal_lifetime_years` (5, Sec. 6.3.1.2). The lifetime model
    estimates it at MSFC's `eol_percentile` (50th) and Cd
    `eol_drag_coeff` (2.2), with the tumbling average area (Secs. 5.9,
    5.2, 5.3);
  - a GEO graveyard orbit: raised by `geo_graveyard_base_m +
    geo_graveyard_per_cr_a_m * Cr * A / m` (235 km + 1000 km per m^2/kg),
    as a Hohmann transfer (Sec. 6.3.1.3).

## Rules and margins

Each rule is a named parameter, `propellant_budget.<name>`.

- `spacemissionstudio assumptions --area propellant_budget` lists the
  values in effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `cam_count_factor` | 4 | [-] | Multiplies the number of collision avoidances entered | AD10 Sec. 5.6 |
| `cam_sma_change_m` | 100 | [m] | The semi-major axis change of one avoidance, up then back | AD10 Sec. 6.2.4 |
| `attitude_propellant_factor` | 2 | [-] | Multiplies the attitude-control propellant entered (+100 %) | AD10 Sec. 5.6 |
| `controlled_last_burn_margin` | 0.15 | [-] | Added to a controlled re-entry's last burn (+15 %) | AD10 Sec. 5.6 |
| `residual_fraction` | 0.01 | [-] | Unusable residual, as a fraction of the tank load | AD10 Sec. 5.8 |
| `uncertainty_fraction` | 0.02 | [-] | Loading and gauging uncertainty, as a fraction of the tank load | AD10 Secs. 5.8, 6.4 |
| `margin_policy` | `ad10_equations` | [-] | The set of margins: AD10's equations or its summary table (below) | AD10 Secs. 5.6, 5.8, 6.4 |
| `eol_drag_coeff` | 2.2 | [-] | Cd of the uncontrolled re-entry estimate | AD10 Sec. 5.2 |
| `operations_drag_coeff` | 3.0 | [-] | Cd AD10 asks for in operations; another is noted | AD10 Sec. 5.2 |
| `operations_percentile` | 95 | [%] | MSFC solar activity of the in-plane estimate and the launch-delay sweep; another in the run is noted | AD10 Sec. 5.9 |
| `eol_percentile` | 50 | [%] | MSFC solar activity of the re-entry estimate | AD10 Sec. 5.9 |
| `geo_graveyard_base_m` | 235 000 | [m] | The fixed part of the graveyard raise | AD10 Sec. 6.3.1.3 (IADC) |
| `geo_graveyard_per_cr_a_m` | 1 000 000 | [m per (m^2/kg)] | The graveyard raise per unit of Cr * A / m | AD10 Sec. 6.3.1.3 (IADC) |
| `convergence_kg` | 0.1 | [kg] | The iteration stops when the total changes by less | AD10 Sec. 6.5 |
| `max_iterations` | 50 | [-] | The most iterations before "did not settle" | SpaceMissionStudio's own choice |
| `launch_delays_years` | 0, 1, 2, 3, 4, 5 | [year] | The launches the launch-delay sweep and the altitude trade repeat the budget for | AD10 Sec. 5.5 |
| `scaled_run_ratio` | 1.05 | [-] | A run shorter than the mission by more than this is scaled up, and noted | SpaceMissionStudio's own choice |
| `altitude_step_km` | 50 | [km] | The spacing of an altitude trade's five default altitudes | SpaceMissionStudio's own choice |
| `altitude_floor_km` | 250 | [km] | The lowest default altitude of an altitude trade | SpaceMissionStudio's own choice |

The residual and the uncertainty follow AD10's equations: 1 % and 2 %.
Its summary table prints 10 % and 20 %, and the notes of the budget say
so. The margin policy below chooses between the two.

## The margin policy: `margin_policy`

`propellant_budget.margin_policy` chooses the set of margins, by name, as
any parameter is set
([Selectable models](README.md#selectable-models)):

```yaml
parameters:
  propellant_budget.margin_policy: ad10_summary_table   # [-] or ad10_equations (default)
```

| Policy | Name | Residual | Uncertainty | Other margins |
|---|---|---|---|---|
| AD10's equations | `ad10_equations` (default) | 1 % | 2 % | the parameters' defaults |
| AD10's summary table | `ad10_summary_table` | 10 % | 20 % | the parameters' defaults |

- **AD10's equations** (`ad10_equations`): it sets nothing. Every margin
  is the default of its parameter. This is the method that the budget
  used before it had the choice.
  - Assumption: the equations are the authority where the summary table
    prints other values.
  - Checked against `tests/test_propellant_budget.py`: the budget applies
    the margins and converges.
- **AD10's summary table** (`ad10_summary_table`): it sets
  `residual_fraction` to 0.10 and `uncertainty_fraction` to 0.20. Every
  other margin is the equations' margin.
  - These two are the only differences between the table and the
    equations that this page records.
  - Assumption: the table's 10 % and 20 % are fractions of the load of
    the tank, as the equations' 1 % and 2 % are. This page does not
    record the table's own basis.
  - Checked against `tests/test_model_registry.py`: the rows are 10 % and
    20 % of the tank, and the note and the records say so.
- **A project's own policy:** a margin that the project file sets itself
  replaces the margin of the policy. With the summary table and
  `residual_fraction: 0.05`, the residual is 5 % and the uncertainty is
  the table's 20 %.
- **Reference:** ESA, *Guidelines for the computation of the Delta-V and
  Propellant Mass budgets*, EOP-FM/2024-07-177, issue 3.0 (AD10): Secs.
  5.6, 5.8 and 6.4, and its summary table.

Where it shows, when a policy sets a margin:

- the note of the budget: "residual and uncertainty are 10% and 20% of the
  tank load (propellant_budget.margin_policy: ad10_summary_table, AD10's
  summary table; AD10's equations give 1% and 2%, Secs. 5.8, 6.4)";
- the calculation of each row that it sets. The source of the input reads
  "parameter: propellant_budget.residual_fraction (set by
  propellant_budget.margin_policy: ad10_summary_table)";
- the record of the budget:
  - `model.models`: the policy, its method, what it sets;
  - the provenance's `configuration.set_by_models`: each value that it
    set, with the default that it replaced;
- **Scenario › Assumptions** (the value, with the policy as its source) and
  `spacemissionstudio assumptions` ("SET BY ...").

With AD10's equations, none of these shows a value set by the policy.

**Constants, not parameters:**

- the Earth's GM (398 600.436 km^3/s^2) and equatorial radius
  (6378.1366 km), from the one set ([Physical constants](constants.md));
- standard gravity `g0` (9.80665 m/s^2, by definition).

## Assumptions

- Every impulsive delta-V uses the circular speed at the operational
  semi-major axis.
- The burns are impulsive. The budget does not include finite-burn
  gravity losses outside the simulations (Sec. 5.4). A finite burn of the
  Mission Sequence gives its own loss
  ([Finite burns and stop events](finite-burns.md#the-gravity-loss)).
- The injection-error correction takes the larger of the semi-major-axis
  and eccentricity corrections, not their sum.
- The drag make-up estimate holds the mass constant at the start of the
  window.

## Not covered

- The number of collision avoidances: ESA's DRAMA computes it. Enter it.
- Hybrid propulsion systems.
- Launch-date effects other than drag, for example the Moon's 18.6-year
  cycle in GEO north-south control.

## How each number was computed

Every number of the budget has its trace (`engine.trace`). The
calculation writes it from the values that it computed with:

- the delta-V of each row and its propellant;
- the thruster efficiency, the exhaust speed and the dry mass with its
  margin;
- the propellant total and the iterations that settled it.

A trace gives the equation, the AD10 section that it comes from, and each
input and intermediate value with its unit and its source:

- `scenario:` the field of the scenario file;
- `parameter:` the named parameter, at the value in effect;
- `constant:` one of the [physical constants](constants.md);
- `last run:` the series of the run;
- `computed:` how it was derived;
- `trace:` another number of the budget.

For example, the propellant of a row is

    m_p = m * (1 - exp(-dV / Ve))   [ESA AD10 Secs. 6.1.3, 6.2.7, 6.3.4]

with `m` the mass before the burn: the dry mass plus the load of the
iteration, less the propellant of the rows above. The delta-V trace of
the row and the trace of the exhaust speed are its inputs.

Where to see the traces:

- `budget --explain` prints every trace, and `budget --out` writes them.
- In the app, select a row on **Orbit › Delta-V and propellant** and click **Show
  calculation**. With no row selected, it shows the total.
- The **Trace** panel shows the trace, with **Open** to each number
  that it is built from.
- `tests/test_trace.py` computes every number again from the inputs of
  its trace alone. The exceptions are the re-entry burn and the drag
  estimate, whose traces name the solver and its inputs.

## Outputs and records

**Orbit › Delta-V and propellant** and `spacemissionstudio budget` print one row
per contributor, and the notes. Each row has its phase, delta-V,
propellant, margin and source. `budget --explain` adds the trace of each
number.

`budget --out FILE.json` writes the record:

- the inputs;
- the rules in effect, under their parameter names;
- the rows with their traces, and the totals;
- the notes;
- the provenance, with the project configuration file and each value
  that it changes.
