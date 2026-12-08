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

The **Trace** panel opens beside the **Inspector**. It shows:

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
- **Reports › Exports › Calculation report...** writes the same as two
  files that a person can read: `calculation_report.md` and
  `calculation_report.html`. The HTML file opens offline in any browser.
- `spacemissionstudio run --out-dir DIR --explain` writes the report too,
  and prints each figure with its calculation.

## Learn more

- [How SpaceMissionStudio computes](../models/how-spacemissionstudio-computes.md):
  the way from a scenario to a number.
- [Reading a run's results](../models/reading-results.md#how-each-figure-was-computed):
  how each headline figure is computed.
- [Read the results](read-the-results.md).

**Next:** [Read the results](read-the-results.md) ·
[Documentation index](../README.md)
