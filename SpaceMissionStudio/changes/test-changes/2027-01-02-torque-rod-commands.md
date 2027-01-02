## The command of the torque rods without an iteration (ROD-1 to ROD-6, 2027-01-02)

- **New:** `tests/test_rod_momentum.py`. Its first test gives the flight
  software eight fields where Basilisk's solver does not converge, and
  compares the dipoles with the exact answer. It fails with Basilisk's
  module. The others compare the law with Basilisk's module and with
  numpy's pseudo-inverse. `cpp/tests/test_native_rod_momentum.py` compares
  the module in C with the one in Python. `tests/rod_rig.py` has what the
  two files share.
- **Stricter:** `tests/golden_capture.py` has no wider tolerance any more
  for templates 21, 23, 26, 27, 33, 34, 48, 51 and 55
  (`AMPLIFIED_SERIES`, `CROSS_LIBRARY_TOLERANCES`). `CROSS_LIBRARY_SERIES`
  and `SPIKED_SERIES` are gone.
- **Changed in `tests/test_golden_outputs.py`:**
  - `test_a_spiked_series_keeps_its_samples_but_not_its_extremes_on_another_library`
    and
    `test_on_another_library_the_rod_command_of_template_51_is_held_to_one_percent`
    became `test_the_rod_command_is_held_as_every_other_output`. It asks for
    what the two allowed to differ.
  - `test_only_the_named_amplified_series_gets_a_wider_tolerance` uses
    template 53, and asks that templates 27 and 33 have none.
  - `test_on_another_library_numbers_are_held_to_one_percent` uses
    template 41, because 21 has no wider tolerance any more.
- **Added to:** `tests/test_windows_stack.py`, `tests/test_licences_tool.py`
  and `tests/test_release_workflow.py` have the module of the rods.
- **Recorded again:** the baselines that `docs/changes.md` lists.
