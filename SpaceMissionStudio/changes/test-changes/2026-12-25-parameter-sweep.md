## Parameter sweeps (PS-1 to PS-8, 2026-12-25)

- New `tests/test_sweep.py` (53 tests). The section: a grid and a
  paired sweep make their points; 14 malformed sweeps are refused with
  their reason; the point limit holds; the section saves only what is
  set and reads back the same; a version 17 file opens and saves as
  18; a rename takes a variable along. The values: every value has one
  writer and a row in the User Manual; each value is written into a
  copy and the scenario keeps its own; an invalid point keeps the
  reason; requirements are judged per point. The runs (Basilisk): three
  paired points on two processes, one invalid, then the kept point
  flown again; a cancelled sweep leaves no child process; the command's
  exit statuses. They fail on the old code (no `sweep` section).
- `tests/test_writing_style.py` checks the new
  `docs/user-manual/sweep.md`.
- `tests/data/scenario_hashes.json` recorded again: the templates move
  to `schema_version` 18, nothing else in them changes.
- `tests/gui/test_field_editability.py` and `tests/test_feature_access.py`:
  the `sweep` fields join the fields without a form, with their reason.
  The sweep editor comes with **Results › Sweep** in part 2.
  `docs/reference/feature-access.md` gives `sweep` a CLI row with the
  status Backlog until then.
