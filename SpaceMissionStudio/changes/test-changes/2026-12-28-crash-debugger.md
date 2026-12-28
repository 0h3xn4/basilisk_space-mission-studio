## Native stacks of crashed test processes on Windows (WIN-10, 2026-12-28)

- `tests/test_crash_evidence.py`: a worker that ends by a fail-fast or by a
  write to memory that is not there leaves its native stack in the log. An
  exception that the process handles itself leaves none. The test of a Qt
  fatal error looks for that stack too.
- The test of ProcDump's log file is gone with ProcDump.
