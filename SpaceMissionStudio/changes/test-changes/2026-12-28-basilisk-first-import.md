## First import of Basilisk in two threads (2026-12-28)

New file `tests/test_basilisk_first_import.py`, no old test changed. Both
tests fail without the fix, the first one with the deadlock error that CI
showed.
