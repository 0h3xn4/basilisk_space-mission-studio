## Script export: the marked values and their import (TR-108 to TR-111, 2026-12-20)

Release R3, slices TR-R3-01 to TR-R3-04
(`docs/developer/transparency-design.md`, "R3" and section 9.1; ICD
5.3.3.13). The owner's TR-2, TR-3 and TR-5 apply.

- **Decision TR-108: the values are a Python literal of the scenario
  file, and PARAMETERS holds only what the configuration changes.**
  `SCENARIO` is `Scenario.to_dict()`, written one key per line with
  double-quoted text and exact numbers (`repr`), so that a diff of two
  scripts reads like a diff of two scenario files. An infinity is
  `1e999`, which `ast.literal_eval` reads back; NaN is refused, as a
  scenario never holds it. `PARAMETERS` holds the configuration's
  overrides, not every parameter: a full list would hide the few that
  the project changes. The text has no date, so the same scenario gives
  the same script.
- **Decision TR-109: a script block is named by its item path, and its
  code is a raw triple-quoted string.** The name in
  `# >>> SCRIPT BLOCK <name> >>>` is the item path
  (`mission_sequence[2].children[0]`): it is unique and needs no new
  field, where a label is optional and need not be unique. A disabled
  block is written too, as the file keeps it. In `SCENARIO` the code is
  the placeholder `"<SCRIPT BLOCK name>"`, so the code is in one place
  only. The code is shown as written in `r'''...'''` with one line break
  added before and after it, which the reader takes off again; code
  that a raw string cannot hold (three quotes, a carriage return, a
  final backslash) is a plain literal. Every code comes back exactly.
- **Decision TR-110: the footer's SHA-256 covers the text outside the
  marked blocks.** The lines inside the marked blocks are left out (the
  marker lines stay), and so is the footer; `\r\n` reads as `\n`, so a
  Windows editor does not break it. Any other change outside the blocks
  is refused (TR-5), even a comment: the check is simple and leaves no
  doubt about what comes back. The reader parses only the blocks with
  `ast` and reads each value with `ast.literal_eval`; a call, an import
  or another name in a block is refused. The file is never run.
- **Decision TR-111: `import-script SCRIPT SCENARIO`, values into a
  file.** The command takes the script and the scenario file that the
  values go into (`--out` for another file, `--dry-run` for the
  differences only), and saves through the change history as the other
  commands that change a file. The scenario keeps the `scenario_id` of
  that file: a script brings values, not another study. A changed
  `PARAMETERS` value is written into the scenario's project
  configuration file with `config.files.set_value` (or `reset_value`
  when it is taken out); a scenario without one is refused, as creating
  a configuration file is a choice for the user. Until the Basilisk
  build of TR-R3-06 on, the script's run part runs the values through
  `api.run`; the series are those of `run --out-dir` (tested within
  1e-6, TR-3).
- **Decision TR-112: the app's import shows the differences, then
  Apply.** File › Import script values... reads and compares in a
  worker, then a window lists each difference (field, now, in the
  script). Nothing changes before **Apply**: a script can change many
  values, and the user should see them first. A script with no
  difference opens no window, only a message.
- **Decision TR-113: Apply is one editor edit; the reason waits for the
  save.** Apply sets the scenario in the editor and records one undo
  step, so Undo takes the whole import back. The file is not written:
  as every other edit, it is saved with Save. The change history is
  written at a save, so the window keeps "values from the script
  <file>" and gives it as the save's reason (`history.save`'s
  `reason`), then forgets it; opening another scenario forgets it too.
- **Decision TR-114: a changed parameter goes into the configuration
  file at once.** The Assumptions page writes a parameter into the
  project configuration file when it is set, and the scenario reads the
  file again; the import does the same, so the two agree. The window
  says that Undo does not take it back. Without a configuration file,
  Apply is off with the reason, as on the command line (TR-111).
