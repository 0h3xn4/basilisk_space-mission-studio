## Home reads only what a template card shows (PERF-1, 2026-12-29)

- **Decision PERF-1: Home's template cards come from
  `schema.load_scenario_summary`.** That read migrates and type-checks
  the file like `load_scenario`, but it leaves out each spacecraft's 3D
  model and does not validate. A card shows only the name, the
  description, the mode, the spacecraft count and the orbit, and none of
  them comes from the model.
- PR 626 put a detailed model in every template, so the 54 templates grew
  from 1.8 MB to 17 MB. Reading them all in full went from about 0.12 s
  to 0.76 s, most of it in the checks of about 14,000 model parts. The
  window build went from 0.85 s to 1.72 s; with this change it takes
  0.86 s again (same machine, Basilisk 2.13).
- Opening a template still goes through `load_scenario`, which checks
  the whole model. The recent files on Home also keep the full read: a
  file that does not pass shows no summary, as before.
- Opening a template now takes about 0.1 s longer than before PR 626.
  The first design checks of the detailed model take that time. This
  change leaves that time as it is.
