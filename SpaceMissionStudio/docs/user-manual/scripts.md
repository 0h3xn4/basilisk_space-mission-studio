# Scenario scripts

Export a scenario as one Python file. Read its values, change them in
an editor, and bring them back into the app. Run the file with Python to
run the scenario without the app.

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
  show more of the build with each release: today the process, the
  tasks, the spacecraft objects and their integrators;
- the code that runs the values;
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

When a call no longer gives what the app builds, the script lists each
difference and stops with exit code 4. This occurs when you change a
value that a call has written out, for example the integrator: export
the script again. `--skip-check` runs the values without the check.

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
`engine/script_calls.py`, `gui/script_export_dialog.py`.

---

**Next:** [Use the command line](command-line.md) ·
[How-to guides](README.md)
