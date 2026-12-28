## Two threads import Basilisk at the same moment (2026-12-28)

- **K44-18 (the package before its parts):** every place that can make the
  first import of Basilisk has `import Basilisk` before
  `from Basilisk.utilities import …`. Python takes a lock for each module.
  `import Basilisk` takes the package's lock, then those of its parts. The
  other form takes the part's lock, then the package's.
- With one of each in two threads, Python ended one of them with a deadlock
  error. One test of 261 failed that way on Linux after the merge of PR
  626. With the package first in both, the second thread waits.
- Not done: a lock of our own around each import. The window's thread
  cannot wait for it, and a forgotten place would fail again.
- `tests/test_basilisk_first_import.py` makes the two imports meet, and
  checks the order in the source. Functions that only run inside a
  simulation are on its list, because Basilisk is loaded by then.
