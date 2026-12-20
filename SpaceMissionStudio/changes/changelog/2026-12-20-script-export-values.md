### Added

- **Export a scenario as a Python script, and bring its values back**
  (transparency release R3, slices TR-R3-01 to TR-R3-04). The new
  command `spacemissionstudio export-script SCENARIO --out FILE.py`
  writes the scenario as one Python file. Its values are in a marked
  block, `SCENARIO = {...}` and `PARAMETERS = {...}`, and each script
  block of the mission sequence is in a marked block of its own, with
  its code as written. Run the file with `python FILE.py OUT_DIR`: it
  runs the scenario and writes the same series as
  `spacemissionstudio run --out-dir`. Change values in the marked
  blocks, then `spacemissionstudio import-script FILE.py SCENARIO`
  brings them back: it reads only the marked blocks, never runs the
  file, validates the values, prints each difference and saves the
  scenario with its change history (`--dry-run` only prints). A changed
  `PARAMETERS` value goes into the scenario's project configuration
  file. A script changed outside its marked blocks is refused: the last
  line holds the SHA-256 of the generated text. Put custom code into a
  plugin or a script block. The later R3 slices replace the run part
  with the Basilisk calls of the build.
- **File › Export script... and File › Import script values...**
  (TR-R3-05) do the same in the app, in a worker. The import shows each
  value that differs before it changes anything; **Apply** sets them as
  one edit that Undo takes back, and the next save writes "values from
  the script ..." into the change history. How-to:
  `docs/user-manual/scripts.md`.
