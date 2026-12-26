# Override a value, a message or a module

Replace a part of the simulation that the scenario builds, on purpose
and with a reason. An override can set a module's value, drive a message
from a file, or put a plugin's function in place of a module.

Run › Pipeline names every module, attribute and message that an
override can use. Its module inspector makes each kind of override.
You can also write them in the scenario file, for example on the JSON
page (**Scenario › JSON**).

## The overrides section

The scenario's `overrides` list holds one entry per override. Each entry
has these keys:

| Key | What it holds |
|---|---|
| `kind` | `value`, `message` or `module` |
| `target` | What the override replaces, as Run › Pipeline names it |
| `reason` | Why the scenario replaces it. Required |
| `value` | For a value: a number, or a list of numbers |
| `file` | For a message: a CSV file, relative to the scenario's folder |
| `plugin` | For a module: `<plugin>:<override>` |

```json
"overrides": [
  {"kind": "value", "target": "sat-1_mrpFeedback.K", "value": 0.5,
   "reason": "a softer attitude loop for the pointing study"},
  {"kind": "message", "target": "sat-1_hillPoint.attRefOutMsg",
   "file": "reference.csv", "reason": "the attitude profile from the ground segment"}
]
```

The build applies the overrides last, before the simulation starts. A
target that the build does not make stops the build, and the message
names the closest module or attribute.

## Set a value

A value override sets an attribute of a module, for example the gain
`K` of `sat-1_mrpFeedback`. The attribute must hold a number, or a list
of numbers. Give a list as long as the attribute. The build reads the
value back after it sets it.

### Override a value in Run › Pipeline

1. Open **Run › Pipeline** and choose the module.
2. In **Parameters as built**, click the value. The source must be an
   engine default, a Basilisk default or an override.
3. Click **Override...**.
4. Type the new value and the reason, then click **Save override**.

Give a list as its numbers in order, for example `0, 0, 0.3`. The
scenario becomes modified, and **Undo** takes the override back. The
page builds the scenario again and shows the value as an override.
Choose an override and click **Override...** to change it or to remove
it. A value from a scenario field or parameter is changed in its form.

The Trace panel shows the same values for a series of the run shown.
Under **How the series was made**, **Values the scenario does not give**
lists the values of the module that made the series. Click
**Override...** on a value to open the same dialog.

## Drive a message from a file

A message override reads a CSV file:

```text
# payload: AttRefMsgPayload
time_s,sigma_RN[0],sigma_RN[1],sigma_RN[2],omega_RN_N[2] (rad/s)
0,0.1,0,0,0
600,0.2,0,0,0.001
```

1. Write the payload type of the message on the first line. Run ›
   Pipeline shows it for each message.
2. Write `time_s` and one column per field or element, in Basilisk's
   units. A unit in parentheses is checked.
3. Start at time 0, and reach the end of the run.

Each row holds until the next row: the values are not interpolated. A
field without a column is 0. The module that made the message still
runs, but every reader gets the file's value. A message that no module
reads through a subscription cannot be replaced.

A run longer than one simulation (a segmented long run) refuses a
message from a file.

### Choose the file in Run › Pipeline

1. Open **Run › Pipeline** and choose the module that makes the message.
2. In **Messages**, click the output message.
3. Click **Drive from a file...**.
4. Click **Choose...** to pick the CSV file, or **Write a template...**.
5. Type the reason, then click **Save override**.

A template has the payload's columns and one row of its defaults at
time 0. Add the rows you need. A file in the scenario's folder is kept
relative to it.

## Put a plugin's function in place of a module

An installed plugin can declare a function that takes the place of a
module ([Add your own models and rules](plugins.md)):

```text
def register(api):
    api.add_module_override("inertial", hold_inertial,
                            inputs=["transNavInMsg"], output="attRefOutMsg")

def hold_inertial(time_s, inputs, state):
    return {"sigma_RN": [0.0, 0.0, 0.0], "omega_RN_N": [0.0, 0.0, 0.0]}
```

The function gets the time [s], the payload fields of each input as a
dict, and a dict that it can keep values in. It returns the fields of
each output. The scenario names it as `"plugin": "acme:inertial"`.

The module does not run. The plugin must write every output of the
module that another module reads. A function that fails stops the run,
and the message names the plugin, the module and the time.

**Consent:** the plugin's Python runs inside the simulation. So Run asks
before it starts, and the command line needs `--allow-scripts`, as for a
script block.

### Choose the function in Run › Pipeline

1. Open **Run › Pipeline** and choose the module.
2. Click **Replace with a plugin...**.
3. Choose the plugin's function and type the reason.
4. Click **Save override**.

The dialog shows what the function reads and writes. **Save override**
stays off while the function does not fit the module.

## Vary a value in a Monte Carlo batch

An override sets one value for every run. To draw a new value in each
run of a batch, add a Monte Carlo dispersion of quantity `attribute`.
Give it the same target, for example `sat-1_mrpFeedback.K`.

- A scenario cannot both override and draw the same attribute. It also
  cannot draw an attribute of a module that a plugin replaces.
- The dispersion form's **Writes** row shows the path that each run
  sets.

[Monte Carlo](monte-carlo.md) gives each step.

## Where an override shows

- **Explain** has an Overrides section: each target, what replaces it,
  and the reason.
- **Run › Pipeline** marks each module with an override: "overridden"
  under its tag, and "Override" after its class in the graph. The
  module inspector lists the module's overrides with their reasons. An
  output message from a file says so under its connections.
- **The build journal** gives the source "Override" and the reason in
  the module inspector of Run › Pipeline.
- **The Trace panel** gives an "Overridden by" row for a series whose
  module, message or value an override replaces.
- **pipeline.json** lists the overrides of the run.
- **The run's provenance** lists each override: the value before and
  after, the file and its SHA-256, or the plugin and its version.

## See also

- [See the pipeline](see-the-pipeline.md): the names of the modules,
  attributes and messages.
- [Monte Carlo](monte-carlo.md): draw a module attribute in each run.
- [The pipeline](../models/dynamics-run-control.md#overrides): how the
  build applies the overrides.

**Next:** [Add your own models and rules](plugins.md) ·
[Documentation index](../README.md)
