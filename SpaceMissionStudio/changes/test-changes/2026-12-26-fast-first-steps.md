## Start, open, undo and type without a pause (2026-12-26)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_results_widget.py::test_the_figure_warm_up_starts_after_the_start_up_read` | expected two warm-ups, the space weather's and the figures' | expects Basilisk's as the third | decision RESP-7 |
| `gui/test_background_threads.py::test_the_warm_ups_and_a_run_s_first_import_take_turns` | checked two warm-ups and a run | also checks Basilisk's warm-up | decision RESP-7 |
