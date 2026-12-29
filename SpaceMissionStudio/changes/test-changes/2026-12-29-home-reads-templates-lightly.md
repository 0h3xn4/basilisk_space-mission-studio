## Home reads only what a template card shows (2026-12-29)

- New `tests/gui/test_home_reads_templates_lightly.py`. For every
  template, the summary read gives the same card texts as the full read,
  without the 3D models. Home builds its cards without one full read of
  a template; before the change it made 54 (decision PERF-1).
- `tests/gui/test_live_run_3d.py`: the live run goes at 100× real time
  (86 s), so it still goes on during the checks, then finishes as fast
  as possible. This is the change PR 642 makes, taken over as it is.
  On a busy Linux CI runner, making the 3D page outlasted the 8.6 s run
  (twice in a row on PR 646).
