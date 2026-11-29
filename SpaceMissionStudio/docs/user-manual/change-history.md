# The change history

See what each save of a scenario changed, when, by whom and why.

Each save adds what it changed to a file beside the scenario:
`mission.json` gets `mission.history.jsonl`. The app does not change
the scenario file for this, so the file stays clean for version control.
Keep the history file with the scenario if you want the record. No run
reads it.

## Read the history in the app

1. Open and save the scenario at least once.
   A scenario that is not saved has no history yet.
2. Click **File › Change History...**, or click **Change History** at the
   top of the **Scenario** area.
   You should see the window **Change history:** and the file name. It
   lists every change, newest first.
3. To see the changes of one spacecraft, choose it in the list at the
   top left.
   The list also shows the scenario's `created` and `replaced` lines.
4. To find a field, type part of its name in the field filter, for
   example `dry_mass` or `orbit`.

The window only reads the file. Open it again to read the file again.

## Read the history on the command line

```bash
spacemissionstudio history mission.json --spacecraft sat-1 --field dry_mass
```

The command prints the same lines, newest first. `--spacecraft` and
`--field` are optional.

## What a line holds

Each value that a save changes gets one line:

| Field | What it holds |
|---|---|
| `format` | The format of the line, 1 |
| `time_utc` | The time of the save |
| `author` | The name in **Settings › Change history › Author**, else your operating-system user name |
| `source` | `app`, or the command that saved the file (`spacemissionstudio generate-constellation`) |
| `kind` | `created` (the first save), `edit`, `override` or `replaced` |
| `path` | The place of the value in the scenario file, for example `spacecraft[sat-1].dry_mass_kg` |
| `old`, `new` | The value before and after the save |
| `reason` | For an override, the reason you gave with **Give a reason...** |

An example:

```json
{"author": "ana", "format": 1, "kind": "created", "new": "my mission", "old": null, "path": "", "reason": "", "source": "app", "time_utc": "2026-11-02T12:00:00Z"}
{"author": "ana", "format": 1, "kind": "edit", "new": 120.0, "old": 100.0, "path": "spacecraft[sat-1].dry_mass_kg", "reason": "", "source": "app", "time_utc": "2026-11-02T12:05:00Z"}
{"author": "ana", "format": 1, "kind": "override", "new": 98.0, "old": 97.8, "path": "spacecraft[sat-1].orbit.inclination_deg", "reason": "launcher's injection", "source": "app", "time_utc": "2026-11-02T12:06:00Z"}
```

## How the app finds the changes

The app compares the file on disk with the text that it saves. So the
record is the same for an edit in a form, in the JSON page (a rename
too) or by a command. The app only adds lines. It never changes or
removes a line.

| Case | What the history gets |
|---|---|
| A save that changes nothing | No line |
| A value that you marked overridden ([Computed and overridden values](../models/value-marks.md)) | A line of kind `override` with your reason |
| The value marks and the preset records | No line: the scenario file already holds them |
| A file that was not a scenario (not JSON, not readable), saved over | One `replaced` line |
| A history file that the app cannot write (a read-only folder, a full disk) | No line. The save continues; the app tells you, and the command line writes a warning |
| A line that is not a change (edited by hand, cut short) | The reader skips it and names it. The file keeps it |

## Set the author

1. Click **Settings** on the navigation rail.
2. In the section **Change history**, type your name in **Author**.

The app and the command line both use this name. The app keeps it in
the plain file `~/.spacemissionstudio/author.txt`. When the field is
empty, a save records your operating-system user name, or "unknown".

## Undo names the edit

**Edit › Undo** (`Ctrl+Z`) and **Edit › Redo** (`Ctrl+Shift+Z`,
`Ctrl+Y` on Windows) show the edit that they change back. An example is
"Undo dry_mass_kg (sat-1)". When one step changed several values, they
show "Undo 3 changes". The tooltip gives the old and the new value.
After the step, the status bar tells what changed back.

Undo works on the edits since you opened the scenario. The history file
keeps what you saved.

Code: `spacemissionstudio/history.py`, `gui/change_history_dialog.py`,
`gui/undo_history.py`.

---

**Next:** [Change a parameter](project-configuration.md) ·
[How-to guides](README.md)
