## The watch over the Linux test workers (2027-01-01, CI-17)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/test_ci_test_watch.py` | – | New: reads memory and the running test, picks the worker to stop, and stops a stand-in hung worker with its stack written | Linux test shard 4 lost its runner twice with no log (CI-17) |
