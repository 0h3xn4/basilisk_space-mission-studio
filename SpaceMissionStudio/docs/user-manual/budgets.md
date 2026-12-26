# Equipment list and power budget

Give a spacecraft an equipment list and system modes. Then get its
static power budget for each mode: the load, the load with margins, and
the power that the source must supply.

The calculation is the static budget of System Budget Studio, with the
same reference numbers
([design note](../developer/system-budget-phase1-design.md)).

The budget is a design check. It does not change a run: the run still
uses the `dry_mass_kg` of the spacecraft and the bus load of its power
budget.

You can edit the section in three ways:

- on **Spacecraft model › Equipment list** (below);
- on the **JSON** page of the **Scenario** area;
- with the IDM-CIC import ([Make it from an IDM-CIC model](#make-it-from-an-idm-cic-model)).

Template 38 ("Budgets: equipment list, power, mass and propellant") has
a complete section to try:

- 12 items, two buses, and four system modes whose duty cycles add up
  to 1;
- a 3D model with a mass limit;
- a small pointing budget and a propellant budget.

 Each of its numbers is an
example, and its source says so.

The group **Equipment list and power modes** on the spacecraft's
**Power** page shows a summary of the section.
**Spacecraft model › Design checks** shows its masses in the mass budget.

## Where the budgets are

Each budget is in the area of its subject:

| Budget | Area and page | Keys |
|---|---|---|
| Equipment list and mass budget | **Spacecraft model › Equipment list** and **Mass budget** | `Ctrl+5` |
| Power budget | **Power › Power budget** ([The Power area](#the-power-area)) | `Ctrl+Shift+4` |
| Pointing error budget | **Attitude › Pointing budget** | `Ctrl+Shift+3` |
| Delta-V and propellant budget | **Orbit › Delta-V and propellant** | `Ctrl+Shift+2` |

1. Click the area on the navigation rail, or press its keys.
2. Click the page in the list of the area.
3. If the scenario has more than one spacecraft, choose one in
   **Spacecraft** at the top. Each page of the area shows that
   spacecraft.

Version 2.31.0 and earlier had a **Budgets** area for the power and
propellant budgets. Its pages moved into these areas.

### Edit the equipment

The page **Spacecraft model › Equipment list** edits the section in
tables:

| Table | What it holds |
|---|---|
| **Equipment list** | One row for each item: name, subsystem, mass column, bus, maturity, mass, the source of the mass, and **Mass in model** |
| **Power modes of** the item picked | Name, average power and its source, peak power and its source (empty: the average), duty cycle |
| **System modes** | Name, duty cycle, and the power mode of each item with power modes. "not listed" means that the mode gives the item no power mode: its power in that mode is unknown |
| **Power settings** | The distribution loss, the system power margin, the converter efficiency of each bus (you can change the bus name here), and the power margin of each maturity category |

The equipment list is at the top. The other three tables are tabs below
it: **Power modes**, **System modes** and **Power settings**.

When every item has the same mass source, the source is shown once
above the list, and the **Mass source** column is hidden. To give an
item a source of its own, choose **Edit sources**. The column then
shows until you choose another spacecraft.

1. To change a cell, double-click it, or select it and type.
2. Press `Enter` to keep the change, or `Esc` to cancel it.
3. To make a number a placeholder, clear it.
   A placeholder shows **TBD** behind a caution icon.

A new item, power mode or bus starts with placeholders: the app never
guesses a number. Each change goes into the scenario at once. **Undo**
(`Ctrl+Z`) cancels it, and **Save** writes it.

A change that makes the section invalid, for example a name used twice,
shows in the **Problems** panel. Double-click the problem to come back
to the page.

A spacecraft without a section shows **Add Budgets Section**. The button
adds a section with one bus, "main", and placeholders for the
efficiency, the distribution loss and the system margin.

### Read the budgets

| Page | What it shows |
|---|---|
| **Power › Power budget** | The power budget of each system mode: the load, the load with the margins, the power at the source, and the peak. When the duty cycles of the modes add up to 1, the last row is the duty-cycle average. Choose a **System mode** to see its items, subsystems and buses. A badge says **Complete** or **Unknown values**, and the notes under it say which number is missing. A cell that the app cannot compute says "unknown". **Computed with** lists the margins, losses and efficiencies that the budget used |
| **Spacecraft model › Mass budget** | The mass budget: the lines of the 3D model and of the equipment list, with the AIAA S-120 growth allowances, and the totals. A placeholder mass reads "unknown", and the badge says that the totals are incomplete. It is the same budget as on **Spacecraft model › Design checks** |
| **Orbit › Delta-V and propellant** | The delta-V and propellant budget ([Lifetime and propellant budget](lifetime-and-budget.md)) |

Each page has **Copy as CSV**. The CSV ends with the provenance of the
scenario: the versions, the SHA-256 of the scenario and the time.

### Keys

| Keys | What they do |
|---|---|
| `Ctrl+5` | Go to the **Spacecraft model** area |
| `Ctrl+Shift+N` | Add an item to the equipment list |
| `Ctrl+Del` | Remove the item picked (**Spacecraft model › Equipment list** only) |
| `Ctrl+Shift+C` | Copy the budget page shown as CSV |
| `Ctrl+C` | Copy the selected rows of a table as tab-separated text |
| `Ctrl+Shift+E` | Add a pointing requirement (**Attitude › Pointing budget**) |
| `Ctrl+Shift+T` | Add a pointing contributor (**Attitude › Pointing budget**) |

The commands are also in **Tools › Budgets** and **Tools › Pointing
Budget**, and in the command palette (`Ctrl+K`, type "budget").

## The Power area

The **Power** area shows the power work of each spacecraft in one place.

1. Click **Power** on the navigation rail, or press `Ctrl+Shift+4`
   (**Go › Go to Power**).
   You should see six pages in the list: **Overview**, **Power system**,
   **Power modes**, **Power budget**, **Energy balance** and **Results**.
2. If the scenario has more than one spacecraft, choose one in
   **Spacecraft** at the top. Every page except **Overview** shows that
   spacecraft.

| Page | What it shows |
|---|---|
| **Overview** | One row for each spacecraft: what describes its power (**Simulated**, **Budget only**, **No power model** or **Needs Full attitude**), the area of the body-fixed panel, the flexible arrays that make power and their drive, the battery capacity, the bus load that the run simulates, and the duty-cycle average of the power budget. The last two columns come from the last run: the lowest battery charge as a percentage of the capacity, and the percentage of the run time in eclipse |
| **Power system** | The **Power** section of the spacecraft's form in the Scenario area. It is the same section: an edit here is an edit of the scenario, and **Edit › Undo** undoes it |
| **Power modes** | The power modes of each item of the equipment list that has power modes, and the system modes that use each power mode. You cannot edit it here: **Edit equipment list** opens **Spacecraft model › Equipment list** |
| **Power budget** | The power budget of each system mode ([Read the budgets](#read-the-budgets)), with its own **Copy as CSV** |
| **Energy balance** | The power of the last run, one row for each whole orbit and a mean: the generation, the load, the net power into the battery, the energy and the lowest charge. Under it, each system mode of the power budget against the mean generation. The list above the tables says what does not agree (see below) |
| **Results** | **Plots** (the plots of the **Power** group: battery charge, array power, drive angles), **Events** (the eclipses on a timeline) and **Array shading** (from the model analyses of the run) |

On **Overview**, pick a spacecraft. **Open power budget** opens its
power budget. **Edit power system** opens its **Power system** page.

The run uses only the power system of the spacecraft. It does not use
the equipment list or the power budget. **Energy balance** puts the two
side by side, so you can see when they describe different spacecraft.
It computes nothing new: the generation is the net power that the run
recorded plus the housekeeping load of the power system. It says when:

- the battery loses energy over the whole orbits,
- the generation is below the duty-cycle average of the power budget
  with its margins, or below the need of a system mode,
- the load of the run differs from the duty-cycle average load of the
  power budget by more than 10 %.

## The budgets section

Each spacecraft can have a `budgets` section:

```json
"budgets": {
  "version": 2,
  "buses": [
    {"name": "main", "converter_efficiency": {"value": 0.9, "source": "PCDU data sheet"}}
  ],
  "distribution_loss": {"value": 0.02, "source": "harness estimate"},
  "power_margins": [
    {"maturity": "estimated", "percent": {"value": 20, "source": "company rule 4.2"}},
    {"maturity": "existing", "percent": {"value": 5, "source": "company rule 4.2"}}
  ],
  "system_power_margin_percent": {"value": 10, "source": "company rule 4.3"},
  "equipment": [
    {
      "name": "OBC", "subsystem": "DHS", "mass_column": "electronics", "bus": "main",
      "maturity": "existing", "mass_kg": {"value": 1.2, "source": "data sheet rev B"},
      "power_modes": [
        {"name": "on", "average_w": {"value": 4.0, "source": "data sheet rev B"},
         "peak_w": {"value": 5.5, "source": "data sheet rev B"}},
        {"name": "off", "average_w": {"value": 0.0, "source": "switched off"}}
      ]
    }
  ],
  "modes": [
    {"name": "nominal", "duty_cycle": 0.8, "units": {"OBC": "on"}},
    {"name": "safe", "duty_cycle": 0.2, "units": {"OBC": "on"}}
  ]
}
```

**Every number has a source.** Write a number as `{"value": ...,
"source": "..."}`. When you do not know it yet, write `{"value": null,
"source": "TBD"}`: a placeholder. The app never counts a placeholder (a
null value, or the source "TBD") as zero. Each result that needs it is
**unknown**. The app refuses a number without a source.

| Field | What it holds |
|---|---|
| `buses` | The power buses, each with its converter efficiency (0 to 1) |
| `distribution_loss` | The part of the power lost between the source and the loads (0 to less than 1) |
| `power_margins` | A power margin in percent for each maturity category of the mass policy of the spacecraft (`estimated`, `layout`, `pre_release`, `released`, `existing`, `measured`) |
| `system_power_margin_percent` | The margin on the sum of the margined loads |
| `equipment` | One entry for each item (below) |
| `modes` | The system modes. `units` gives each item one of its power modes. An item that a mode does not list has an unknown power in that mode. `duty_cycle` (optional) is the part of the time in the mode. When all modes have one and they add up to 1, the budget also gives the time-weighted average |

The fields of an item in `equipment`:

| Field | What it holds |
|---|---|
| `subsystem` | The functional subsystem (AOCS, DHS, EPS). The budget groups by it |
| `mass_column` | An AIAA S-120 column (`electronics`, `structure`, `wire_harness`) for the mass growth allowance. Empty: the largest allowance of the row |
| `bus` | The bus that the item uses (necessary when it has power modes) |
| `maturity` | Its maturity category, for the mass growth allowance and the power margin |
| `mass_kg`, or `mass_in_model: true` | The mass, or `true` when the 3D model already holds the mass of the item |
| `power_modes` | Each with its `average_w` (while on), `peak_w` (default: the average) and `duty_cycle` (the part of the time that it is on, default 1). An item without power modes, for example a structure, is in the mass budget only |

The names in each list are unique. The section has its own `version`.

**Older versions:** a scenario file with a `budgets` section is at
schema version 5. SpaceMissionStudio 2.10.0 and earlier cannot open it.
The section's own version is 2 since the pointing error budget, and 3
since the time between attitude fixes. A version 1 or 2 section opens as
before, and the app saves it as version 3. Version 2.15.0 and earlier
cannot read version 2. Version 2.17.0 and earlier cannot read version 3.

## How the budget is computed

For each system mode:

| Step | Formula |
|---|---|
| Effective power of an item | average power × duty cycle |
| With its margin | effective power × (1 + margin / 100), the margin of its maturity |
| Bus load | the sum of the effective powers on the bus |
| With the system margin | the sum of the margined powers × (1 + system margin / 100) |
| At the source | load / (converter efficiency × (1 − distribution loss)), for the load and for the margined load |
| Peak | every item at its peak at the same time, with the same margins and losses |
| Spacecraft | the sum of the buses |

When a margin is missing, the budget still gives the load and the power
at the source without margins.

## Make it from an IDM-CIC model

```bash
spacemissionstudio idm-import model.idm scenario.json --spacecraft sat-1 --budgets
```

The command writes the section from the model
([Import from IDM-CIC](idm-cic.md#power-from-the-model)):

- one item for each imported unit that uses power, with its power modes;
- one system mode for each system mode of the model, with its duty
  cycle.

 The model
gives no converter efficiency, distribution loss or margin, so they are
placeholders: set them. When you import the model again later, the app
keeps the items that you renamed, their maturity and bus, and your own
items.

## Print the budget

```console
$ spacemissionstudio budgets scenario.json
my-sat: power budget, 2 system mode(s), 1 item(s) with power modes
  Mode     Duty [-]  Load [W]  With unit margins [W]  With system margin [W]  Source [W]  Source with margins [W]  Peak [W]  Peak source with margins [W]
  nominal       0.8         4                    4.2                    4.62     4.53515                   5.2381       5.5                       7.20238
  safe          0.2         4                    4.2                    4.62     4.53515                   5.2381       5.5                       7.20238
  nominal, bus main (efficiency 0.9): load 4 W, with margins 4.62 W, at the source with margins 5.2381 W
  safe, bus main (efficiency 0.9): load 4 W, with margins 4.62 W, at the source with margins 5.2381 W
  duty-cycle average: load 4 W, at the source with margins 5.2381 W
```

| Option | What it does |
|---|---|
| `--spacecraft NAME` | Chooses a spacecraft (default: the first) |
| `--csv` | Prints the totals of each mode as CSV |
| `--explain` | Prints the rule of each finding |

From Python: `api.power_budget(scenario)` ([The Python API](../api.md)).

## The pointing error budget

The `pointing` part of the section (version 2 and later) holds the
pointing error budget that **Attitude › Pointing budget** edits:

```json
"pointing": {
  "line_of_sight": "z",
  "requirements": [
    {"name": "APE", "index": "absolute", "kind": "performance", "axis": "line_of_sight",
     "limit_arcsec": {"value": 30, "source": "mission requirement MR-12"},
     "probability": {"value": 0.9973, "source": "mission requirement MR-12"}}
  ],
  "contributors": [
    {"name": "st-1 noise", "kind": "knowledge", "behaviour": "random", "sensor": "st-1",
     "spread_arcsec": {"x": {"value": 5, "source": "scenario: sat.sensors[st-1].params.noise_arcsec"},
                       "y": {"value": 5, "source": "scenario: sat.sensors[st-1].params.noise_arcsec"}}},
    {"name": "thermal distortion", "behaviour": "periodic", "distribution": "sinusoidal",
     "spread_arcsec": {"x": {"value": 4, "source": "thermal analysis TA-3"}},
     "period_s": {"value": 5900, "source": "orbit period"}}
  ]
}
```

The `pointing` part can also hold `attitude_fix_interval_s`, the time
between two attitude fixes in seconds, with its source. **Attitude ›
Pointing budget** shows it as **Time between attitude fixes [s]** and its
**Source**. When it is empty, it is TBD.

**Add Scenario Sensors** uses this time for each gyroscope that it adds.
The angle error about each axis is the rate noise `gyro_noise_rad_s`
times sqrt(time × 1 s). The device catalog gives the rate noise for a
1 s tick. For example, 1e-5 rad/s over 100 s gives 1e-4 rad, about
20.6 arcsec. When the time is TBD or not given, the gyroscope is TBD. A
contributor in the list keeps its value when you change the time later.

A requirement has these fields:

| Field | Values |
|---|---|
| `index` | `absolute`, `mean`, `relative`, `drift`, `reproducibility` |
| `kind` | `performance`, `knowledge` |
| `axis` | `x`, `y`, `z`, `line_of_sight` |
| `limit_arcsec` | The limit |
| `probability` | No default |
| `interpretation` | `temporal`, `ensemble`, `mixed` (recorded) |
| `window_s`, `stability_s` | The windows |
| `modes` | The system modes that it applies to |

A contributor has these fields:

| Field | Values |
|---|---|
| `kind` | `performance`, `knowledge`, `both` |
| `behaviour` | `bias`, `random`, `periodic`, `drift`, `transient` |
| `distribution` | `gaussian` (the spread is 1 sigma), `uniform` (a half-width), `sinusoidal` (an amplitude) |
| `mean_arcsec`, `spread_arcsec` | For each axis. When an axis is not given, the contributor does not act about it |
| `period_s` | For a periodic contributor |
| `group` | A correlated group |
| `equipment`, `sensor` | The equipment item or the scenario sensor that it comes from |

The behaviour of a contributor sets the indices that it goes into. A
periodic contributor goes in by the part of it that the window sees:

| Behaviour | Absolute | Mean | Relative | Drift | Reproducibility |
|---|---|---|---|---|---|
| bias | yes | yes | no | no | no |
| random | yes | no | yes | no | no |
| periodic | yes | share | share | share | share |
| drift | yes | yes | no | yes | yes |
| transient | yes | yes | yes | no | no |

For each index and axis:

- the means add;
- independent deviations add as a root sum of squares;
- the deviations of a group add linearly.

The value about an axis is |mean| + k × std. Here k is the two-sided
normal factor of the probability (3.0 for 0.9973). About the line of
sight, the value is the length of the mean across it plus a deviation
term. That term is the larger deviation of its two axes times
sqrt(−2 ln(1 − probability)). A
placeholder makes each value that needs it **TBD**, never zero.

```console
$ spacemissionstudio budgets scenario.json --pointing
```

The command prints the result table. For each requirement, it prints the
contributors that go into it, with their share, and why a value is TBD.
`--csv` prints it as CSV.

### The errors measured from a run

A run can show what the spacecraft really did. With `--run N`, the
command also measures the performance errors of saved run N (the
`runs` command lists the saved runs):

```console
$ spacemissionstudio budgets scenario.json --pointing --run 3
```

After the budget, a second table gives each requirement the measured
error beside the value of the budget, with its own margin and status.
`--store` names another run store. With `--csv`, the measured rows come
after the budget, after a blank row. In the app, **Attitude › Pointing budget**
shows the same table for the last run, under **Measured from Run N**.

- The run must record the attitude error. A Mission Plan and comms
  pointing record it. Another spacecraft gets **not measured**.
- **Absolute**: the error that the requirement's probability of the
  samples do not exceed.
- **Mean**: the same, over the means of consecutive windows of the
  observation period. Only full windows count.
- **Relative**: the same, over the distance of each sample from the mean
  of its window (the stability time, if given).
- Knowledge, drift and reproducibility are **not measured**.

The run records the angle of the whole error. About one axis, or across
the line of sight, the absolute and mean values are upper bounds. The
relative value is not a bound: an error that only turns in direction
does not change the angle. One run gives the temporal view only. The
rules are in [Reading a run's results](../models/reading-results.md#pointing-errors-measured-from-a-run).

### The errors over a Monte Carlo batch

A batch shows how the errors spread over many runs. With `--batch DIR`,
the command also measures the performance errors over the Monte Carlo
batch in folder DIR (its summary):

```console
$ spacemissionstudio budgets scenario.json --pointing --batch runs/batch-1
```

A table follows the budget. Per requirement, it gives the
interpretation and the runs judged. The value over the batch stands
beside the value of the budget, with its margin and status. With `--csv`, these rows come last, after a
blank row. In the app, **Attitude › Pointing budget** shows the same
table for the batch that **Results › Monte Carlo** shows, under
**Measured over the Monte Carlo batch**.

- The batch keeps each run's attitude error when the scenario has a
  pointing budget. The runs must record the error: a Mission Plan or
  comms pointing records it. A batch made before 2.31 gives **not measured**: run
  it again.
- **Temporal**: each run's own value at the probability over its time.
  **Worst run** names the worst run. **Not met** counts the runs over
  the limit (k of N). **Upper bound** bounds that share
  (Clopper-Pearson at the requirement's probability).
- **Ensemble**: at each time, the value at the probability over the
  runs. The table shows the largest over time.
- **Mixed**: every sample of every run together, the value at the
  probability.
- A crashed run counts as not meeting the requirement. When the crashed
  runs are more than the probability allows, the status is **not met**.
- Within a run, the absolute, mean and relative values follow the rules
  above, with the same limits.

## What the checks say

The **Problems** panel lists what the section leaves unknown:

| Rule | When |
|---|---|
| `budget.placeholder` | A number that the budget uses is a placeholder, or is not given |
| `budget.unit_not_in_mode` | A system mode does not give an item one of its power modes |
| `budget.no_margin` | An item has no maturity, or its maturity has no power margin |
| `budget.mode_duty_sum` | Each mode has a duty cycle, and they do not add up to 1 |
| `budget.mass_unknown` | The mass of an item is a placeholder: the mass budget leaves it out |

---

**Next:** [Power, link and data](power-link-and-data.md) ·
[How-to guides](README.md)
