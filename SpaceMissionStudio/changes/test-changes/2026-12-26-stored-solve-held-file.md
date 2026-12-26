## A stored solve held for a moment (STORE-1, 2026-12-26)

- New: `tests/test_run_store_thermal.py::test_a_stored_solve_held_for_a_moment_by_another_process_still_reads`.
  The JSON file is refused twice, as on Windows while a virus scanner
  holds it, and the solve still reads. A file refused every time raises
  as before.
