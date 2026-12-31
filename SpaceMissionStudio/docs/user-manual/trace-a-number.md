# Trace a number

Find how the app computed any number of a run: the equation, the inputs
and where each input came from.

## Trace a number in the app

1. Run the scenario.
2. Select the number, for example a card of **Results › Overview**. A
   figure of the budget, End of Life, the Dashboard or the Timeline works
   too. A small calculator icon shows on the number under the pointer.
3. Press `Ctrl+Shift+I`, click the calculator icon, or right-click the
   number and choose **How was this computed?**.

The **Trace** panel opens beside the **Inspector**.

![Results › Overview of template 22 with the Trace panel on the right: the eclipse time of 528 min, its equation, and the 31 680 s in 15 eclipses that it comes from](../images/trace_panel.png)

It shows:

- the value, its unit, and the model that computed it;
- the equation, with **Open model page** for the model's own page;
- each input, with its value, its unit and its source. **Go to** opens
  the source: a scenario field, a parameter, a constant, a series or a
  data file. **Open** shows the trace of an input that is itself
  computed;
- for a value of a series, how the series was made: the Basilisk module
  and its message, the task and the rate.

While a number is selected, the **Inspector** shows its trace in
short: the value, the equation and the inputs.

## Trace a point of a plot

1. Click a point of a plot. The time cursor moves to it.
2. Right-click the plot and choose **Why this value?**.

The **Trace** panel shows that sample of the series and how the series
was made. The calculator button in the plot's row of buttons shows how
the whole series was made.

## Trace the inputs of a sample

A series that a Basilisk module writes can go back one step further.

1. Trace a point of a plot (above).
2. Under **How the series was made**, click **Trace inputs at this
   time**.

The app runs the scenario again up to that sample, with the run's own
seeds, in the background. **Cancel** stops it. The panel then shows:

- the sample as recorded, as run again, and whether the two agree;
- each message that fed the module at that time, field by field.

For example, in the template "07 - Attitude pointing with real ADCS
hardware", the control torque comes from the attitude guidance error
and the wheels' speeds. **Copy JSON** and **Export...** include the result.

A series computed after the run, a Mission Sequence and a Monte Carlo
case cannot be traced this way; the panel says why.

## Trace a Monte Carlo statistic

1. Open **Results › Monte Carlo** and its **Statistics** tab.
2. Select a cell, for example a percentile, and press `Ctrl+Shift+I`.
   The spread and extreme tiles above the tabs work too.

The **Trace** panel lists the value of each run that counted and names
the runs left out. A percentile shows its p and the method.

**Go to**
on a run opens the **Runs** tab with that run picked. Its row shows
what it drew. **Run this case** runs it again with its seeds. Its
`run<N>.json` in the batch's folder holds the drawn values and the
seeds. A large batch lists its first 100 runs; **Copy JSON** holds all.

## Trace a tile of the overview

The tiles of **Scenario › Overview** have the action too. They show
the number of spacecraft, the run's length and the gravity model. For
one spacecraft, they also show its orbit, inclination and altitude. The orbit tile's trace
says why the orbit is or is not called Sun-synchronous. **Go to** on
an input opens its field.

## See where an input value came from

Click into a field of the scenario. The **Inspector** shows:

- the field as the scenario file names it, its value and default with
  the unit, its allowed values and its help;
- where its value came from: the scenario file, a preset or an imported
  file; the last saved change to it, with who made it and why; and
  whether the app computed it for you.

## Keep the traces of a run

- Each run folder of `spacemissionstudio run --out-dir DIR` holds
  `trace.json`: each headline figure with its trace, and how each series
  was made. **Export all** and the app's saved runs hold it too.
- **Exports › All exports › Calculation report...** writes the same as two
  files that a person can read: `calculation_report.md` and
  `calculation_report.html`. The HTML file opens offline in any browser.
- `spacemissionstudio run --out-dir DIR --explain` writes the report too,
  and prints each figure with its calculation.

## Learn more

- [How SpaceMissionStudio computes](../models/how-spacemissionstudio-computes.md):
  the way from a scenario to a number.
- [Reading a run's results](../models/reading-results.md#how-each-figure-was-computed):
  how each headline figure is computed.
- [Monte Carlo statistics](../models/monte-carlo-statistics.md#how-each-statistic-was-computed)
  and [Explain](../models/explain.md#how-each-tile-was-computed): how
  each statistic and each tile is computed.
- [Read the results](read-the-results.md).

**Next:** [Read the results](read-the-results.md) ·
[Documentation index](../README.md)
