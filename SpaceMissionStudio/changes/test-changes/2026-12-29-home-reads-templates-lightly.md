## Home reads only what a template card shows (2026-12-29)

- New `tests/gui/test_home_reads_templates_lightly.py`. For every
  template, the summary read gives the same card texts as the full read,
  without the 3D models. Home builds its cards without one full read of
  a template; before the change it made 54 (decision PERF-1).
- `tests/gui/test_live_run_3d.py`: the live run lasts 0.25 day (21.6 s at
  1000× real time) instead of 0.1 day (8.6 s). The 3D page is made with
  the run's first state. On a busy Linux CI runner, making it took
  longer than the short run, which then ended before the test saw 20
  live frames. That happened twice in a row on PR 646; it did not happen
  in a local run.
