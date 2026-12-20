## Monte Carlo cancel test: an empty run file is not a written run (2026-12-19)

`test_run_worker.py::test_a_monte_carlo_batch_can_be_cancelled_keeping_the_runs_finished[2]`
failed on Windows (develop 3c31c87, CI run 50527406624): the batch was
cancelled, but no run was finished and no summary was written. The test
cancels once `_written_runs` sees one complete run file. Basilisk's
controller opens a run file, then pickles into it; until the file is
closed, the gzip header and the data wait in the writer's buffer, so the
file is empty. Python's gzip reads an empty file as an empty stream
without an error, so `_written_runs` counted the empty file as complete
and the test cancelled before any run was written. Reproduced by holding
every run file open and empty for 1 s after it is created (a throwaway
`sitecustomize`, not committed): cancelled with 0 runs and no summary,
with 1 and 2 threads; with this change, 1 and 2 runs and a summary.

- `_written_runs` counts a file only when its gzip stream reads back
  completely and holds at least one byte. No app code changes.
- `test_a_run_file_still_being_written_is_not_counted_as_written` now
  also checks the just-opened, still empty file: it is there for
  `finished_cases` but not written (fails with the old count). Its other
  checks are unchanged.
