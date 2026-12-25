# Step and inspect a run

Run a scenario one step at a time. Stop it at a time, an event or a
condition. Read its messages and states, and set a value while it is
paused.

## Start a debug run

1. Open a scenario.
2. Beside **Run** in the top bar, choose **Debug run**. The menu has it
   as **Run › Debug › Debug run (step and inspect)**.
3. Click **Run**, or press `Ctrl+R`.

The run stops at its start, at t = 0 after the first task step. The
**Run** area shows the controls and the **Inspect** panel. The line at
the top of the panel says where and why the run stopped, for example
`Paused at t = 0.000 s (2026-01-01T00:00:00.000Z): at the start of the run.`

## Move the run on

| Control | Key | What it does |
|---|---|---|
| **Continue** | `F5` | Runs until a breakpoint, a pause or the end |
| **Pause** | `F6` | Stops the run at the end of its next task step |
| **Step** | `F10` | Runs one task step, then stops again |
| **Run to** | (none) | Runs to the target chosen beside it: a mission time, the next event or the next Mission Sequence command |

The menu has the controls in **Run › Debug**. A control that cannot be
used now is off. Its tooltip says why.
**Cancel** (`Esc`) ends the debug run. The app keeps the results that
the run made up to then.

## Read the messages and the states

The run is read only while it is paused.

1. Open the **Messages** tab. It lists each output message of the run,
   with its module and whether it is linked.
2. Click a message. Its payload shows under the list, field by field,
   with the units.
3. Open the **States** tab for the position, velocity, attitude and
   body rate of each spacecraft.

A message that is not linked is not read. A read would link it, and that
can change the run.

## Watch a field

1. On **Messages**, click a message, then choose a number of it under
   the payload.
2. Click **Watch**.

The **Watches** tab keeps the field's value at each task step and plots
it as the run goes. **Stop watching** removes the field. The line under
the panel gives the cost of the watches and breakpoints per task step.

## Stop the run at a breakpoint

1. Open the **Breakpoints** tab.
2. Under **Add a breakpoint**, choose one:

   | Breakpoint | When the run stops |
   |---|---|
   | **At a time** | At the first task step at or after the mission time |
   | **On an event** | At a pass, an eclipse, a burn or an attitude mode change; one spacecraft or any |
   | **On a condition** | When a watched field rises above, falls below or crosses a value |

3. Click **Add breakpoint**. Then click **Continue** (`F5`).

**Switch on or off** keeps a breakpoint but stops on it no more.
**Remove** deletes it. The app keeps the breakpoints of each scenario
file for the next session. The watches are kept for this session only.

## Set a value while paused

- **A field of a message:** on **Messages**, choose the number, type
  the value beside **Set value**, and click **Set value**. The value
  holds until the message's module writes it again.
- **A state:** on **States**, under **Set a state**, choose the
  spacecraft, the state and the element, type the value, and click
  **Set state**. The next task step starts from it.

The run's provenance keeps each value set, with the time and the value
before. **Provenance** on the **History** tab of the **Run** area shows it. **Trace inputs at this
time** refuses such a run: a run again from the scenario would not have
the values.

## See why a controller decided

In a debug run, these controllers keep a log of their decisions: orbit
keeping, phasing, GEO station keeping and data handling. A decision is,
for example, a burn that starts or ends, a link that closes or opens, or
the transmitter that switches.

1. After the run, click a point of one of their plots.
2. Right-click the plot and choose **Why this value?**.

The **Trace** panel names the last decision of the controller up to
that point, with its rule and the values that it compared. A run that is
not a debug run keeps no log.

## Debug one case of a Monte Carlo batch

1. Choose **Debug run** beside **Run**.
2. In the batch's results, choose the case and click **Run this case**
   ([Run one case again](monte-carlo.md#run-one-case-again)).

The case runs as a debug run, with the seeds of the batch.

## Learn more

- [Start a run](../../USER_MANUAL.md#start-a-run): the run modes.
- [See the pipeline](see-the-pipeline.md): the modules and messages of
  a scenario.
- [Trace a number](trace-a-number.md): how a number of a run was
  computed.

**Next:** [Trace a number](trace-a-number.md) ·
[Documentation index](../README.md)
