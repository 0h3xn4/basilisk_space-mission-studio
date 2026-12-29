## pytest's walk over the loggers and a thread that adds loggers (2026-12-29)

- New `tests/test_logger_walk.py`: a thread adds 1,000 loggers while
  the test enters pytest's `catching_logs` again and again. Before the
  change in `tests/conftest.py` it failed with "dictionary changed size
  during iteration" in every run (decision CI-13).
