# Scenario scripts

Export a scenario as one Python file. Read its values, change them in
an editor, and bring them back into the app. Run the file with Python to
run the scenario without the app. An analysis page gives its numbers as
a short script too ([Copy an analysis as a script](#copy-an-analysis-as-a-script)).

The script has these parts:

- the **values**: the lines between `# >>> SCENARIO VALUES >>>` and
  `# <<< SCENARIO VALUES <<<`. `SCENARIO = {...}` holds the scenario
  file's content, and `PARAMETERS = {...}` the values that your project
  configuration changes ([Change a parameter](project-configuration.md));
- one **script block** for each script step of the mission sequence:
  the lines between `# >>> SCRIPT BLOCK <name> >>>` and
  `# <<< SCRIPT BLOCK <name> <<<`, with the step's code as written. The
  name is the step's place in the sequence, for example
  `mission_sequence[7]`;
- the **Basilisk calls** in the function `build_basilisk()`: the calls
  that the app makes to build the simulation. A value comes from
  `SCENARIO` or `PARAMETERS` where the app knows its source; else the
  value is written out, with a comment that names its source. The calls
  make the whole build: the process and the tasks, the spacecraft with
  their integrators, mass properties and initial states, the gravity
  bodies and SPICE, the environment and the forces, the power, data and
  comms modules, the wheels, thrusters and sensors, the flight software
  with its configuration messages, SpaceMissionStudio's own modules and
  the recorders;
- the code that runs the values with the app, and prints how it runs
  them;
- the last line: the SHA-256 of the text outside the marked blocks.

## Export a script

1. Click **File › Export script...**, or type `export script` in the
   command palette (`Ctrl+K`).
2. Choose the file. The app suggests the scenario's name with `.py`.

A message tells you when the app wrote the file. To run it, use the
Python that has SpaceMissionStudio and Basilisk:

```bash
python mission.py results/
```

First it builds the simulation with its Basilisk calls and compares the
result with the app's build of the same values. It prints how many
values it checked. Then it runs the values with the app and writes one
CSV file per series and `provenance.json` into `results/`, as
`spacemissionstudio run --out-dir` does. It also runs the scenario's
script blocks: they are Python code.

The check compares the processes and the tasks, the order of the
modules in each task, each value that the calls set, the configuration
messages that the modules read, and the connections between Basilisk's
modules. For every template, the script writes the same series as the
app's run of the same values, within 1e-6 of each series' scale.

When a call no longer gives what the app builds, the script lists each
difference and stops with exit code 4. This occurs when you change a
value that a call has written out, for example the integrator: export
the script again. `--skip-check` runs the values without the check.

To see how the app runs the values without running them, use `--plan`:

```bash
python mission.py --plan
```

The script prints the run: one run to the stop time, a long run in
segments with their lengths, or the mission sequence; the re-entry
checks; the recording interval and the output folder. A mission
sequence is printed as Python: one call per command, `if` and `while`
with their conditions, and the code of each script block. Then the
script stops and writes nothing. It prints the same lines before each
run.

When the app cannot build the scenario as it writes the script (for
example, a reference file is not installed), the script has its values
but no Basilisk calls. The app tells you so. Export the script again
when the build works.

## Bring the values back

1. Change values between the marked lines, or the code of a script
   block. Change nothing else: the app refuses a script that was changed
   outside its marked blocks. Put other code into a plugin
   ([Add your own models and rules](plugins.md)) or a script block.
2. Click **File › Import script values...** and choose the file.
   The app reads the marked blocks only. It never runs the file.
3. The window **Import script values** shows each value that differs,
   with the value now and the value in the script.
4. Click **Apply**.
   The scenario now has the script's values. **Edit › Undo** takes all
   of them back in one step. The next save writes "values from the
   script ..." into the change history ([The change history](change-history.md)).

A changed `PARAMETERS` value goes into the project configuration file
at once, as the Assumptions page sets it. Undo does not take it back. A
scenario without a project configuration file cannot take a changed
parameter: add one on the Assumptions page first.

## Copy an analysis as a script

The analysis pages have a **Copy as script** button: the lifetime, the
propellant budget with its launch delays and altitude trade, the link
budget, the design checks, the re-entry estimate, the power, mass and
pointing budgets, Lifetime against altitude, the thermal analysis, the
model analyses, the control margins, the controller test and the plan.

1. Compute the analysis on its page.
2. Click **Copy as script**.
   A message tells you that the script is on the clipboard.
3. Paste it into a file, and run it with the Python that has
   SpaceMissionStudio.

The script holds the scenario's values as the page computed them, edits
that you did not save yet included. When the page took its numbers
from a run, the script runs the same values first (the thermal page:
the values of the run, and the thermal model as the editor has it).
Then it calls the Python API ([The Python API](../api.md)) with the
page's options, and prints each number that the page shows, with its
label. The button is off until the page has numbers. On the plan page
it gives the plan as scheduled, so it is off after you edit the plan.

**Results › Compare** and **Results › Monte Carlo** have the button too.
On Compare, the script runs each ticked run again. It uses the values
and the project parameters of each run. Then it compares the oldest
ticked run with each other run (`api.compare`). It prints each figure
of the summary and each event, as the page shows them.

On Monte Carlo, the script runs the batch again (`api.monte_carlo`)
into a new folder. It prints the runs, the failed runs and the spreads
at the end of each spacecraft. The button is on only while the scenario
open is the batch's own, unchanged: its SHA-256 must be the one that
the batch recorded. A thermal or operations batch has no script.

## From the command line

```bash
spacemissionstudio export-script mission.json --out mission.py
spacemissionstudio import-script mission.py mission.json --dry-run
spacemissionstudio import-script mission.py mission.json
```

`--dry-run` prints the differences and writes nothing. Without it the
command saves the scenario, with its change history; `--out` writes
another file. The ICD gives the format of the script (section 5.3.3.13
of `compliance/docs/ICD.md`).

Code: `spacemissionstudio/engine/script_export.py`,
`engine/script_calls.py`, `engine/script_run.py`,
`engine/analysis_script.py`, `gui/script_export_dialog.py`,
`gui/copy_as_script.py`.

---

**Next:** [Use the command line](command-line.md) ·
[How-to guides](README.md)
