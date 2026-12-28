## The evidence report of a run with dropped steps (2026-12-28)

- `tests/test_fil_report.py`: a long plot with a stretch without numbers,
  and a line without any, are drawn. Before the fix the first one raised
  the error that failed the Windows job of `develop` at `b4cfbb6a`.
