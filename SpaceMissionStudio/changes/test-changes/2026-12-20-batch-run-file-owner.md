## Monte Carlo run files: owner check (AR-7, 2026-12-20)

- `tests/test_monte_carlo.py`: new `test_a_run_file_another_account_could_have_written_is_never_unpickled` (POSIX only), three cases: a run file owned by another account (the test changes `os.getuid` in `engine.monte_carlo`), one writable by every account, and a link. Each holds a pickle that would leave a marker file; the marker must not appear and the case must count as failed. It fails on the old code (the payload ran in all three).
