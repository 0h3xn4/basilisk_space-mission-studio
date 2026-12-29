## Home reads only what a template card shows (2026-12-29)

- New `tests/gui/test_home_reads_templates_lightly.py`. For every
  template, the summary read gives the same card texts as the full read,
  without the 3D models. Home builds its cards without one full read of
  a template; before the change it made 54 (decision PERF-1).
