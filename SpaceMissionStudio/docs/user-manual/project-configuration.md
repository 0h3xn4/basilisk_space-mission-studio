# Change a parameter

Change a rule or a margin that an analysis uses, for one project,
without a change to the code.

The rules and margins are named parameters, for example
`propellant_budget.cam_count_factor`: the AD10 factor of 4 on the number
of collision avoidances. Each parameter has a default, a unit, a source
and limits. A project changes them in a configuration file. Each result
records what the file changed.

These areas have parameters:

- the propellant budget and the orbital lifetime;
- the RF link, data handling and power;
- how the app reads the results of a run;
- the integration and run control, and the data rules of the
  environment;
- the orbit controllers (station keeping, phasing, GEO station keeping)
  and the ROE formation guidance;
- the attitude thrusters of the flight software and the navigation
  filters;
- the pre-run checks, Explain and the Monte Carlo statistics;
- the analyses built on the 3D model and the re-entry casualty estimate.
 [Models](../models/README.md) gives the page
of each area. Each page tells what each parameter does, with its
source.

## See the parameters

In the app, click **Assumptions** in the scenario tree. On the command
line:

```console
$ spacemissionstudio assumptions
propellant_budget:
  propellant_budget.cam_count_factor                       4.0 [-]              AD10 Sec. 5.6
  propellant_budget.cam_sma_change_m                     100.0 [m]              AD10 Sec. 6.2.4
  ...
```

## Change a parameter in the app

1. Click **Assumptions** in the scenario tree.
2. Click **New...**.
   The app writes a configuration file next to your scenario. The file
   lists every parameter, commented out, and the scenario names it. To
   use a file that you already have, click **Choose...** instead.
3. Select a parameter.
   You should see what it controls, its source and the values that it
   can take.
4. Type the value and click **Set**.
   The app checks the value against the limits of the parameter. It
   writes the value into the file, on the line of that parameter, so
   your comments stay.

| Control | What it does |
|---|---|
| **Reset to default** | Comments the line out again |
| **Changed values only** | Lists only the changed values. They are in bold |
| **Remove** | The scenario names no configuration file. Each value goes back to its default; the file stays |

## Change a parameter with files

1. Write the file of defaults next to your scenario:

   ```console
   $ spacemissionstudio assumptions --yaml > project.yaml
   ```

   Each line in it is commented out, so it changes nothing yet.
2. Uncomment the lines to change and set the values. Write the reason in
   a comment:

   ```yaml
   format: 1
   parameters:
     propellant_budget.residual_fraction: 0.05   # [-] our tanks: 5 % measured
   ```

3. Name the file in the scenario, relative to the folder of the scenario
   file:

   ```json
   "config_file": "project.yaml"
   ```

   In the app, **Scenario › Assumptions › Choose...** does this.
4. Check the scenario:

   ```console
   $ spacemissionstudio validate scenario.json
   OK: 'my mission' -- 1 spacecraft, schema version 16, epoch 2030-01-01T00:00:00
   CONFIG: project.yaml changes 1 parameter(s); ...
   $ spacemissionstudio assumptions scenario.json --changed
   Configuration: project.yaml (SHA-256 ...)
   propellant_budget:
     propellant_budget.residual_fraction  0.05 [-]  AD10 Sec. 5.8  CHANGED (default 0.01)
   ```

   The app checks each value against the limits of its parameter. A
   value outside them makes the scenario invalid, and the message names
   the parameter.

The app reads a configuration file only when a scenario names it. A
configuration file in the folder changes nothing by itself.

## Choose a model

Where an analysis can be done in more than one way, the way is also a
parameter. You set it by the name of the model.

| Parameter | Models | What it chooses |
|---|---|---|
| `monte_carlo.spread_statistic` | `population` (default), `sample` | The statistic of the spread of a Monte Carlo batch |
| `propellant_budget.margin_policy` | for example `ad10_summary_table` (residual 10 %, uncertainty 20 %) | A set of margins for the propellant budget |
| `dynamics.shadowing_bodies` | `central_body` (default), `tracked_bodies` | The bodies that shadow a spacecraft from the Sun. With `tracked_bodies`, the Moon also shadows an Earth orbiter (add the Moon to the third bodies) |
| `link.atmospheric_loss` | `none` (default), `itu_r_p676` | The loss of the radio link in the atmosphere. ITU-R P.676-13 gives the oxygen and water-vapour attenuation at the elevation of each sample, for the surface conditions that you give |
| `power.degradation` | `none` (default), `yearly_rate`, `radiation_dose` | The degradation of the solar cells with time in orbit ([Power](power-link-and-data.md#power-panel-and-battery)) |

Examples:

```yaml
parameters:
  monte_carlo.spread_statistic: sample   # [-] population (default) or sample
```

```yaml
parameters:
  propellant_budget.margin_policy: ad10_summary_table   # [-] residual 10 %, uncertainty 20 %
```

```yaml
parameters:
  dynamics.shadowing_bodies: tracked_bodies   # [-] or central_body (default)
```

```yaml
parameters:
  link.atmospheric_loss: itu_r_p676                 # [-] or none (default)
  link.surface_water_vapour_density_g_m3: 12.0      # [g/m^3] a humid site
```

```yaml
parameters:
  power.degradation: yearly_rate          # [-] or radiation_dose, none (default)
  power.years_in_orbit_at_start: 5.0      # [year]
```

The ITU-R P.676-13 model needs the data file Part 1 of the ITU. Get it
in the **Reference data** window ([Reference data](reference-data.md)).

A margin that you set replaces the margin of the policy. `assumptions`
marks each value that a policy set ("SET BY ...").

The **Assumptions** page lists the models of each choice by title. The
app refuses a name that is not one of them. Each model's method,
assumptions, references and tests are on its page
([Selectable models](../models/README.md#selectable-models)). A Monte
Carlo batch keeps the statistic that it was run with, and its page names
it.

## What the results record

- The rows and notes of the budget use the values in effect. With the
  file above, the residual row reads "5% of tank".
- A run's `provenance.json` holds `configuration`, and so do the `--out`
  records of `lifetime` and `budget`. It gives the file, its SHA-256, and
  each value that it changes with the default that it replaces.
- A reproduction bundle (`run --bundle`) holds a copy of the file, and
  `reproduce` uses the copy.

---

**Next:** [Add your own models and rules](plugins.md) ·
[How-to guides](README.md)
