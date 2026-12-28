# Run many variations at once (Monte Carlo)

Run a scenario many times with small random changes, and see how far
apart the results go.

![Results › Monte Carlo for template 25: tiles with the spread at the end, and the plot of the spread over the time of the run](../images/monte_carlo_tab.png)

## Prepare a batch

1. Click **Monte Carlo** in the scenario tree.
2. Tick **Enabled**.
3. Set **Number of runs** (up to 100 000) and **Processes** (the runs at
   the same time).
   The batch uses at most one process for each CPU.
4. Optional: set a **Batch seed** for an independent batch.
   With **Not set**, two batches of the scenario draw the same values.
   With a seed, another seed gives other draws, and the same seed gives
   the same batch.
   Optional: set **Sampling** to **Latin hypercube**. Then the runs
   share the range of each one-number dispersion, one run in each equal
   part.
5. Under **Dispersions**, click **Add**, and set the dispersion: the
   **Quantity**, the **Spacecraft** and the spread.
   A new dispersion starts at the value of the spacecraft (dry mass, or
   drag or radiation-pressure coefficient), with no spread. Make its
   **Bounds [lo, hi]** wider, or give it a **Std deviation**, to make it
   vary.
6. Set the run mode beside **Run** in the top bar to **Monte Carlo**.
   If the batch is off, **Run › Run** tells you so and offers
   **Enable Monte Carlo**.
7. Optional: on **Run › Run**, set the **Archive folder**.
   The app keeps it for the scenario. Without it, **Run** asks for a
   folder.
8. Click **Run**.
   The app saves each run in the folder. The progress in the status bar
   counts the cases done.

To stop the batch, click **Cancel run** or press `Esc`. The finished
runs stay in the folder, and **Results › Monte Carlo** opens on them.

| Quantity | What varies | Kinds |
|---|---|---|
| `dry_mass_kg` | Dry mass [kg] | uniform, normal |
| `attitude_sigma_bn` | Start attitude, Euler angles [deg] (saved in rad) | uniform_euler_mrp |
| `orbit_elements` | Each orbital element of the start orbit | normal, uniform |
| `inertia_kg_m2` | The inertia [kg m^2] | normal |
| `angular_rate_bn_b` | Start body rate [deg/s] | normal, uniform |
| `drag_coeff`, `srp_coeff` | The drag or solar-pressure coefficient | uniform, normal |
| `density_scale` | A scale on the atmospheric density that drag reads [-]. 1 is the density of the atmosphere model | uniform, normal |
| `burn_magnitude_error` | The size of each burn of the spacecraft [%], added to the commanded delta-V | normal, uniform |
| `burn_direction_error` | The direction of each burn of the spacecraft: 1-sigma turn about each axis across it [deg] | normal |
| `thruster_force_error` | The maximum thrust of each thruster of the spacecraft [%], added to it | normal, uniform |
| `thruster_misalignment` | The direction of each thruster of the spacecraft: 1-sigma turn about each axis across it [deg] | normal |
| `wheel_coulomb_friction` | The Coulomb friction of each reaction wheel of the spacecraft [N m] | normal, uniform |
| `wheel_torque_bias` | A constant torque added to each reaction wheel's command [N m] | normal, uniform |
| `propellant_mass_kg` | The propellant in the fuel tank at the start [kg] | uniform, normal |
| `center_of_mass_b_m` | The centre of mass of the hub, each axis [m], added to the configured one | normal, uniform |
| `attribute` | One attribute of a module, named as Run › Pipeline names it, in Basilisk's unit | uniform, normal |

The form's **Writes** row shows the Basilisk paths that the dispersion
sets in each run. Each run's `runN.json` names its draws by the same
paths. Hover over the row to see what each path's first part stands for.
When the batch cannot draw the dispersion, the row starts with
"Not drawn:" and gives the reason.

The inertia and the body rate need **Full attitude**. The coefficients
need drag or solar pressure on.

**The density scale** belongs to the atmosphere, not to one spacecraft,
so its form has no spacecraft. Each run draws one scale. For the full
run, each spacecraft with drag reads the density of the model times that
scale.

- It works with each atmosphere model (NRLMSISE-00, exponential,
  tabular).
- It needs at least one spacecraft with drag on.
- A scenario has at most one density scale.
- A new one starts at 1 with no spread. Make it wider, for example
  uniform from 0.7 to 1.3.
- The **Runs** table shows the drawn scale as "atmospheric density
  scale [-]".

**A module attribute** is any number that a module of the built
simulation holds, for example the gain `K` of `sat-1_mrpFeedback`. Use it
for what no other quantity covers.

- Choose the quantity `attribute`, then type the target as
  `<module tag>.<attribute>`. Run › Pipeline names the modules and their
  attributes.
- The draw replaces the value as built, in Basilisk's own unit.
- The attribute must hold one number with a fraction. An element of a
  list is refused.
- A scenario draws each attribute at most once. An attribute that an
  override sets cannot be drawn.
- A target whose module the build does not make stops each run with the
  reason. The batch lists the runs as failed.
- The **Runs** table names the draw by its target.

**The burn errors** are the execution errors of a spacecraft's burns in
the Mission Sequence: each `maneuver` and each `lambert_transfer` of that
spacecraft. The run draws new errors for each burn that it executes.

- The magnitude error is a percentage of the commanded delta-V. For
  example, normal with mean 0 % and 1-sigma 1 %. It cannot be below
  -100 % (no burn).
- The direction error turns the burn about the two axes across it. Each
  angle has a normal draw with mean 0 and the 1-sigma that you give in
  degrees.
- A Lambert transfer is solved from the true state, then flown with the
  error, as a real thruster would fly it.
- It needs an enabled burn of the spacecraft in the Mission Sequence. A
  spacecraft has one error of each kind at most.
- A new one starts at no error. Make it wider.
- The **Runs** table shows each burn's drawn error, numbered in the order
  of the run, for example "sat-1 burn 2 direction error [deg]".
- The batch seed draws the same errors again, and **Run this case**
  flies the case with its errors.

**The thruster errors** are the force and the direction errors of each
thruster of a spacecraft. Each thruster draws its own errors, once per
run.

- The force error is a percentage of the thruster's maximum thrust. The
  force and the propellant flow change together, so the specific impulse
  stays the same.
- The misalignment turns the thruster's direction about the two axes
  across it, with a normal draw for each angle (1-sigma in degrees).
- The flight software keeps the nominal thrust and direction, as on a
  real spacecraft.
- The thrusters must fly: thruster actuators with a flight software
  mode, and momentum dumping when the spacecraft also has reaction
  wheels.
- A thruster with `thrBlowDownCoeff` cannot take a force error: its
  thrust follows the tank pressure.
- The **Runs** table shows one value per thruster, for example "sat-1
  thruster thr-3 misalignment [deg]".

**The wheel errors** are the friction and a torque bias of each reaction
wheel of a spacecraft. Each wheel draws its own values, once per run.

- The friction is the wheel's Coulomb friction torque in N m. The draw
  replaces the value of the wheel's settings. It cannot be below 0.
- The torque bias is added to the torque that the flight software
  commands. The wheel still applies its own torque limit.
- The wheels must fly: reaction wheel actuators with a flight software
  mode.
- The **Runs** table shows one value per wheel, for example "sat-1 wheel
  rw-2 torque bias [N*m]".

**The propellant load** is the propellant in the spacecraft's fuel tank
at the start of the run.

- It needs a fuel tank whose thrusters fly.
- It stays from 0 to the tank's capacity.
- A new one starts at the tank's own load, with no spread.
- The propellant of station keeping and constant thrust does not vary.

**The centre of mass** varies on each axis around the hub's configured
centre of mass. It needs **Full attitude**. The flight software does not
use the centre of mass, so it does not change. The **Runs** table shows "sat-1 centre of mass
x [m]" and the y and z axes.

## State a requirement

Under the dispersions, **Requirements** holds limits on one outcome of
each run.

1. Click **Add requirement** (or **Add**).
   You should see the form of the requirement.
2. Choose the **Spacecraft** and the **Outcome**.
   The outcomes are the figures of **Results › Overview** for one run.
   Examples: lowest altitude [km], delta-V [m/s], lowest battery charge
   [W*h].
3. Set the **Limit**: **At least** or **At most**, in the unit of the
   outcome.
4. Set the **Confidence [-]** of the bound, between 0 and 1.
   It has no default: you choose it.
5. Optional: tick **Judge against an allowed probability**.
6. Set the **Allowed probability [-]**: the probability of not meeting
   the requirement that you accept.

The limit and the confidence start at **Not set**. Until you set both,
the **Problems** panel names the missing field.

## Add your own outcome

A custom outcome reduces one recorded series of a spacecraft to one
number per run. Under the dispersions on the **Monte Carlo** page,
**Custom outcomes** lists them:

1. Click **Add outcome**.
   The app adds the largest body rate of the first spacecraft and opens
   its form.
2. Set the name, the spacecraft, the series, the reduction and, if
   necessary, the column. The **Series** list gives the series that a
   run of the scenario records for that spacecraft. You can also type
   a name. A note says when the app does not expect that series. A
   run without it gives no value.

In the scenario file (the **JSON** page), the outcomes are under
`monte_carlo`:

```json
"outcomes": [
  {"name": "peak_wheel_speed", "spacecraft": "sat-1",
   "series": "rw_speeds", "reduction": "maximum_magnitude"}
]
```

- `series` is the name of the series after the spacecraft's name, as
  **Results** shows it. Examples: `rw_speeds`, `attitude_sigma_BN`,
  `body_rate_omega_BN_B`.
- `reduction` is one of `minimum`, `maximum`, `mean`, `final` and
  `maximum_magnitude`. The first four take one `column` (for example
  `"column": "x"`) when the series has several. `maximum_magnitude`
  takes the largest length of the vector of all columns.
- The **Runs** table shows the outcome, with the unit of the series.
- A requirement can limit it: its **Outcome** list shows it as "(custom
  outcome)" when the scenario has it.
- A run that does not record the series has no value. A requirement
  counts that run as not evaluated, and the run log says why.

## Read the batch

**Results › Monte Carlo** opens on the batch.

| Part | What it shows |
|---|---|
| The tiles | How many runs succeeded and failed (the tooltip names the failed runs), and the 1-sigma spread at the end along track, radially and across track |
| **Plots** | The altitude of each run and its offset from the mean, and the spread over time. The envelopes of the altitude and of each offset give the percentiles of all the runs at each step |
| **Runs** | What each run drew, where it ended, and its outcomes (the **Overview** figures of that run). A crashed run shows what it drew and the status "crashed". Sort a column to see which drawn value goes with the largest offset. **Export table CSV...** saves the table, with the provenance of the batch in `<file>.provenance.json` beside it |
| **Requirements** | For each requirement: the runs evaluated (N), the runs that do not meet it (k), the estimate k/N, and the exact upper bound at its confidence. With an allowed probability, the verdict: **met** or **not shown**. A crashed run counts as not meeting each requirement. Pick a requirement for its convergence plot: the estimate and the upper bound after each case, in case order, and the allowed probability as a dashed line |
| **Statistics** | For each outcome: the runs that recorded it (N), the minimum, the percentiles (1, 5, 50, 95 and 99 % by default) and the maximum. Pick a row for its empirical distribution: the fraction of runs at or below each value, a step plot that ends at 1 |
| **Sensitivity** | Spearman's rank correlation of each drawn value with each outcome, the strongest first, with N for each pair. "—" where a value does not vary. Pick a row for the scatter plot of the runs |

Read the bound next to the estimate. An example: 20 runs without a
failure, at a confidence of 0.95, only show that the probability is
below 0.139. Read a correlation as "goes with", not "causes".

**Export report...** (beside **Open results...**) writes all of this to
one file, Markdown (`.md`) or JSON (`.json`). The report holds the
settings, the dispersions, the spread, the requirements with their
verdicts, the statistics, the sensitivity, the crashed runs and the
provenance. The provenance holds the SHA-256 of the scenario and of the
data files, and the versions. The numbers are those of the view.

The app writes the report in the background, and a message tells where.

The spread is the population standard deviation of the runs. A project
file can choose the sample one instead
([Choose a model](project-configuration.md#choose-a-model)). The page
names the statistic, and a batch keeps the one that it was run with.

The percentiles, their method and the correlation are project
parameters (`monte_carlo.percentiles`, `monte_carlo.percentile_method`,
`monte_carlo.sensitivity_measure`). A batch keeps the ones that it was
run with. For a thermal or operations batch, the band around the mean is
the mean plus and minus 3 standard deviations of the runs. Its label
says "not a probability bound".

Too few runs to show a requirement met? Click **Add cases...** (beside
**Export report...**). The app first offers the number of runs that the
requirements still need, if no more runs fail. It runs the cases as a
batch runs: the progress bar counts them and **Cancel** stops them. Each
new case draws what a bigger batch draws for it, as `--add-cases` does
(below).

The open scenario must be the scenario of the batch, unchanged, or the
**Problems** panel says why no case was added. A thermal or operations
batch and a Latin hypercube batch cannot take cases. If you cancel, the
batch stays as it was. **Run this case** also runs an added case.

To open a batch that you ran before, click
**Run › Open Monte Carlo results...**. If the open scenario is not the
scenario of the batch, a warning under the title tells so, with both
scenario hashes.

Before a batch, the **Problems** panel checks the dispersions of the dry
mass, the drag coefficient and the SRP coefficient. It warns when one no
longer contains the value of the spacecraft. When you edit the spacecraft, the dispersion
keeps its own numbers.

## Run one case again

To look at one case in detail, for example the run with the lowest
altitude:

1. Open the scenario of the batch, not changed.
2. Open its batch in **Results › Monte Carlo**.
3. On the tab **Runs**, sort the column that you need and pick the run.
4. Click **Run this case** (under the table, in the right-click menu,
   or `Ctrl+Shift+R`).
   The case runs again with the same drawn values and random seeds, so
   it gives the outcomes of the batch. It opens in **Results** as a
   normal run, with each series, the events and the **Overview**.

A case that crashed in the batch crashes again with its own error. The
**Run › Log** shows it in full.

The app does not run the case in these conditions:

| Condition | What the Problems panel shows | What to do |
|---|---|---|
| The scenario changed after the batch | The SHA-256 of the scenario now and at the batch | Open the scenario of the batch and try again |
| A reference data file changed after the batch (a newer space-weather download, new or updated Earth orientation files, another support-data file) | The file, with its SHA-256 now and at the batch | Put the files of the batch back (roll back a download in the **Reference data** window), or run the batch again |

The window checks only the scenario before it starts the case. The app
checks the data files when it builds the case, so the run shown before
is already cleared then. A batch made by 2.13.1 or earlier did not keep
its data files, so the app does not check them for its cases.

## From the command line or Python

```bash
spacemissionstudio monte-carlo spacemissionstudio/scenarios/templates/25_monte_carlo_orbit_and_drag_dispersions.json --archive-dir mc
spacemissionstudio monte-carlo spacemissionstudio/scenarios/templates/25_monte_carlo_orbit_and_drag_dispersions.json --archive-dir mc --case 7 --out-dir case7
spacemissionstudio monte-carlo spacemissionstudio/scenarios/templates/37_monte_carlo_requirements_and_sensitivity.json --archive-dir mc37 --runs 60 --processes 4 --report mc37.md
spacemissionstudio monte-carlo spacemissionstudio/scenarios/templates/37_monte_carlo_requirements_and_sensitivity.json --archive-dir mc37 --add-cases 40
spacemissionstudio monte-carlo --summarize mc37 --csv runs.csv --report mc37.json
python3 examples/monte_carlo_spread.py --runs 20 --archive mc_out
```

`monte-carlo` prints the batch seed (when one is set), the range of each
outcome, the requirements, the outcome statistics and the ten strongest
correlations. Under the requirements, **Convergence** gives each
requirement's estimate and bound after a quarter, a half, three
quarters and all of the cases. Its last column gives the runs needed to
show the requirement met, if no more runs fail.

Too few runs to show a requirement met? `--add-cases M` adds M cases to
the batch in `--archive-dir`. Each new case draws what a bigger batch
draws for it, so the result is the same as one batch of all the cases.
The scenario must be unchanged since the batch, and the batch's
summary (`batch_results.npz` and `.json`) must hold its cases. A batch
from an older version can have no such summary: run it again.

The added cases' message files go beside the batch's, as
`<name>.added-<first case>.data`. If the added cases cannot be read or
moved into the batch, the batch stays as it was, and you can add them
again.

[Use the command line](command-line.md#check-and-run)
gives each option. It exits with status 3 when a run failed, else 5 when
a requirement with an allowed probability is not shown met
([Exit codes](command-line.md#exit-codes)).

You can receive a batch folder from a colleague and use it with
`--case`, `--summarize` and `--add-cases`. These read only the summary
(`batch_results.npz` and `.json`) and the `run<N>.json` files, never the
`.data` files. The `.data` files are pickle files, which can run code
when a program loads them. Do not open the `.data` files of another
person's batch in other tools, such as Basilisk's or pandas.

From Python, `api.monte_carlo_case(scenario, "mc", 7)` returns the
results of the run.

The example prints the spread day by day. It ends with a line like
`day 3.00: 1-sigma 447.9 km along track`. Its 20 runs took 2 to 3
minutes in our clean-install tests.

## With your flight software

A batch can fly each case with your flight-software program in the loop.
Tick **Fly every case with your flight software in the loop**, or add
`--sil sat-1=<program>`. See
[Flight software and SIL](flight-software-and-sil.md#in-a-monte-carlo-batch).

## Templates

| Template | What it shows | Time |
|---|---|---|
| **09** | Varies the mass of a drag-free orbit, and shows that this changes nothing | |
| **25** | Varies the orbit and the drag coefficient. The runs spread about 150 km a day along track | |
| **37** | The satellite of 25 for half a day: 30 runs with a batch seed and two requirements. One requirement is met (its 90 % bound is under the allowed probability). The other shows its estimate and bound. The **Sensitivity** tab finds that the drag coefficient drives the decay | About a minute in one process |
| **44** | Draws the other five quantities for a microsatellite on wheels in Sun pointing: the start attitude, the body rate, the inertia, the SRP coefficient and the density scale. In 12 runs, the density scale alone sets the orbit. **Run this case** shows that each case turns onto the Sun within 5 minutes | About half a minute |

**More detail:** User Manual chapter 11,
[Monte Carlo](../../USER_MANUAL.md#11-monte-carlo-running-many-variations-at-once).

---

**Next:** [Lifetime and propellant budget](lifetime-and-budget.md) ·
[Read the results](read-the-results.md)
