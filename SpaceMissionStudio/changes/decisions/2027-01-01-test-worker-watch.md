## A watch over the Linux test workers (CI-17, 2027-01-01)

- **Decision CI-17: the Linux test step runs `scripts/ci_test_watch.py`
  beside pytest.** On 2027-01-01 Linux test shard 4 lost its hosted
  runner twice. Each time the step had run for about 67 minutes, and it
  took 29 on the re-run. GitHub kept no log, so nothing named the test.
- The watch reads `/proc` every 10 s. Every 5 minutes it prints the
  memory left and each worker's memory and test, from the order files of
  the crash evidence (SRelD K-44).
- It stops the worker that uses the most memory with `SIGABRT` when less
  than 1 GB is left. It stops a worker that has run one test for more
  than 30 minutes. The longest Linux test takes about 14 minutes.
  A worker still there a minute later gets `SIGKILL`.
- pytest-xdist then reports the worker as crashed while it ran that
  test, so the runner keeps its log. No new dependency: the watch reads
  `/proc` itself, instead of pytest-timeout and psutil.
