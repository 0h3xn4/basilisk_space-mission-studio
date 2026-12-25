## Trapped radiation belts (2026-12-25)

- New: `tests/test_magnetic_shell.py`, `tests/test_radiation_belts.py`,
  `tests/test_trapped_radiation.py` and
  `tests/gui/test_radiation_belts_page.py`.
- `tests/conftest.py` keeps the user's downloaded AE8 maps out of every
  test. The fixture `real_ae8` gives them to the tests that check the real
  maps. Those tests skip when the maps are not on the computer, as in CI:
  the files must not be in the repository (decision RAD-3).
- `tests/test_network.py` and `tests/test_writing_style.py` list the new
  download and the new model page.
