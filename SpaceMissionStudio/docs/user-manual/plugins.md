# Add your own models and rules (plugins)

Add the models, checks and parameters of your organization without a
change to the code of SpaceMissionStudio.

Write them in a small Python package of your own, and install it next to
SpaceMissionStudio. The app then loads them, and records them with each
run, as it does its own.

## What a plugin can add

| It can add | Where it shows | Recorded |
|---|---|---|
| **Parameters** of its own, `<plugin>.<name>` | On the **Assumptions** page and in `assumptions`. A project configuration file sets them, as any other parameter ([Change a parameter](project-configuration.md)) | In the configuration of the run |
| **Rules**: a pre-run check, with its rule, why it matters and how to fix what it finds | With the other pre-run warnings, under the rule `<plugin>.<rule>` | In the warnings of the run |
| **Models** for a choice that takes one (below) | As one more model of that choice, with its method, inputs, outputs, assumptions, references and evidence | In the models of the run, with the name of the plugin |
| **Ground tool writers**: the files that one more ground tool needs for the [ground link](../models/ground-link.md) | `ground-link files --tool <name>` | No: they change no run |

These choices take the model of a plugin:

| Choice | The model of the plugin gives |
|---|---|
| `link.atmospheric_loss` | `implementation(rf_link, elevation_deg, scenario)`: the loss [dB] at that elevation. The loss is in the link margin, the margin series and the live link of data handling and flight software, as for the ITU-R P.676 model. The link-budget calculation shows it as "Atmospheric gases" |
| `power.degradation` | `implementation(years, scenario)`: F(t) [-], the fraction that the arrays keep after that many years in orbit. The ultraviolet and thermal-cycling factors apply, as for the built-in models |
| `propellant_budget.margin_policy` | No code: the margins that it sets (`sets`) are the model |

A plugin **cannot** add something that Basilisk must simulate: a sensor,
an actuator, a flight-software mode, an atmosphere or a shadow model.
These are part of the simulation, and they need a change to the code of
SpaceMissionStudio.

**Caution:** a plugin is Python code. It runs with your rights, as each
package that you install does. Install only plugins that you trust.

## Write a plugin

A plugin is a function `register(api)`. The package names it as an
entry point in the group `spacemissionstudio.models`. The name of the
entry point (`acme` below) is the name of the plugin: the area of its
parameters and the prefix of its rules. The name must be new. Use
lower-case letters, digits and underscores, and not one of the areas of
SpaceMissionStudio.

This example adds four parameters, a check and three models. Its
references are placeholders: put the number of your own document there.
The tests (`tests/test_plugins.py`) run the code below as it is, so it
works.

```python
"""acme_rules: ACME's own SpaceMissionStudio models and checks."""

import math

from spacemissionstudio.config import registry

DOCUMENT = "ACME-EXAMPLE-001 (a placeholder: your own document here)"


def register(api):
    zenith = api.add_parameter(
        "zenith_loss_db", 0.4, "[dB]",
        "The atmosphere's loss at the zenith in acme's flat-atmosphere model.", DOCUMENT, minimum=0.0)
    lowest = api.add_parameter(
        "lowest_elevation_deg", 5.0, "[deg]",
        "Below this elevation acme's flat-atmosphere model takes the loss at it.", DOCUMENT,
        minimum=0.1, maximum=90.0)
    yearly = api.add_parameter(
        "loss_per_year", 0.02, "[-]",
        "The fraction of their power the arrays lose each year in acme's linear model.", DOCUMENT,
        minimum=0.0, maximum=1.0)
    stations = api.add_parameter(
        "min_ground_stations", 2, "[-]",
        "The fewest ground stations acme accepts for a mission.", DOCUMENT, kind="integer", minimum=1)

    def flat_atmosphere(rf_link, elevation_deg, scenario):
        theta = max(float(elevation_deg), registry.value(lowest, scenario))  # [deg]
        return registry.value(zenith, scenario) / math.sin(math.radians(theta))  # [dB]

    api.add_model(
        "link.atmospheric_loss", "acme_flat", "ACME's flat atmosphere",
        "A = A_zenith / sin(max(theta, theta_min)).",
        inputs=("The station's elevation theta [deg]", f"{zenith} A_zenith [dB]", f"{lowest} theta_min [deg]"),
        outputs=("The loss A [dB] at each elevation",),
        assumptions=("A flat, uniform atmosphere: the path is the zenith one over sin(theta)",
                     "The frequency does not change the loss"),
        references=(DOCUMENT,), evidence=("tests/test_plugins.py",), implementation=flat_atmosphere)

    def linear(years, scenario):
        return max(0.0, 1.0 - registry.value(yearly, scenario) * years)  # [-]

    api.add_model(
        "power.degradation", "acme_linear", "ACME's linear loss",
        "F(t) = max(0, 1 - k t).",
        inputs=("The years in orbit t [year]", f"{yearly} k [-]"),
        outputs=("The fraction of power the arrays keep, F(t) [-]",),
        assumptions=("The same loss every year",), references=(DOCUMENT,),
        evidence=("tests/test_plugins.py",), implementation=linear)

    api.add_model(
        "propellant_budget.margin_policy", "acme_margins", "ACME's margins",
        "ACME's own residual and uncertainty margins.",
        inputs=("None: the margins are ACME's fixed values",),
        outputs=("propellant_budget.residual_fraction and .uncertainty_fraction [-]",),
        assumptions=("ACME's margins for every phase of the mission",), references=(DOCUMENT,),
        evidence=("tests/test_plugins.py",),
        sets=(("propellant_budget.residual_fraction", 0.03),  # [-]
              ("propellant_budget.uncertainty_fraction", 0.15)))  # [-]

    def enough_stations(scenario):
        needed = registry.value(stations, scenario)
        found = len(scenario.ground_stations)
        if found < needed:
            yield (f"{found} ground station(s): acme needs at least {needed}", found, needed)

    api.add_rule(
        "ground_stations", "A mission has at least acme.min_ground_stations ground stations.",
        "ACME's operations need a second station for the passes the first one misses.",
        "Add a ground station, or set acme.min_ground_stations in the project file.",
        enough_stations, parameter=stations)
```

A check gives one item for each thing that it finds: the message, or the
message, the value found and the limit. When a check fails to run, the
app gives a warning ("check not run"). The other checks continue.

1. Declare the entry point in the `pyproject.toml` of your package:

   ```toml
   [project.entry-points."spacemissionstudio.models"]
   acme = "acme_rules:register"
   ```

2. Install the package in the same Python environment as
   SpaceMissionStudio. While you work on it, use `pip install -e .`.

## Write the files of a ground tool

Many ground tools read XTCE 1.2 and need no writer. For one that does not,
a plugin adds a writer. It gets the description of the run and returns the
texts of its files. The app writes them into a folder with the name of the
writer.

```py
import json


def write(run):
    """{path in the folder: text}"""
    return {f"{craft.name}.json": json.dumps({
        "address": run.address, "port": craft.port,
        "values": {packet.parameter(value): value.unit
                   for packet in craft.description.packets for value in packet.values}})
        for craft in run.spacecraft}


def next_steps(run):
    """What the user does with the files, for next_steps.txt."""
    return f"Open {run.folder} in the ACME console."


def register(api):
    api.add_ground_tool_writer("acme_console", "ACME console", transports=["tcp"], commands=False,
                               write=write, next_steps=next_steps)
```

- `run` is a `RunLinks` of `spacemissionstudio.ground_link.writers`. It has
  the scenario's name, the address, the transport and the folder. It has one
  `SpacecraftLink` for each spacecraft: its port, its description and the
  text of its XTCE file.
- `transports` has what the tool can use, the best first.
- Give texts only. Start no program and open no connection.
- The app does not replace a file that it did not write, or that somebody
  changed.

## Check the plugin

```console
$ spacemissionstudio plugins
acme  (acme-rules 1.0)
  parameters: acme.zenith_loss_db, acme.lowest_elevation_deg, acme.loss_per_year, acme.min_ground_stations
  rules: acme.ground_stations
  models: link.atmospheric_loss: acme_flat, power.degradation: acme_linear, propellant_budget.margin_policy: acme_margins
```

In the app, click **Assumptions** in the scenario tree. The line
**Plugins:** under the file field names the loaded plugins. The page
lists their parameters with the others, as `spacemissionstudio
assumptions` does. Their models are in the values that each choice can
take.

A plugin can fail to load: an error in `register`, a name that is
already used, or a model for a choice that takes none. Then the app
leaves it out, and removes all that it added. The **Assumptions** page
and `plugins` give the reason, and `plugins` exits with status 5. The
other plugins still load.

To load no plugin, set `SPACEMISSIONSTUDIO_PLUGINS=0` in the
environment.

## Choose its models

Choose the models of a plugin as the built-in ones, in the project
configuration file:

```yaml
parameters:
  link.atmospheric_loss: acme_flat
  power.degradation: acme_linear
  acme.zenith_loss_db: 0.6
```

## What a run records

- The provenance (`provenance.json`, **Results › Overview ›
  Provenance**) lists the loaded plugins: the name, the distribution, the
  version and what each one added.
- The run records each model that it used, with the name of its plugin.
- It records where each value came from, as for the built-in parameters.
- A colleague who opens your exported file sees which plugins it needs.
  Where the plugin is not installed, the app refuses a configuration
  that chooses its model, and names the model.

---

**Next:** [Change a parameter](project-configuration.md) ·
[How-to guides](README.md)
