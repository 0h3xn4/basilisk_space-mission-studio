## Two-body drift tolerance by integrator (DEC-11445, 2026-12-25)

- `tests/test_results.py`: new `test_an_adaptive_integrator_gets_the_fine_tolerance_and_a_fixed_step_one_the_blow_up_one` and `test_a_small_drift_and_its_tolerance_read_as_numbers_not_as_zero_percent`. Both fail on the old code.
- `tests/test_config.py`: `_DYNAMICS_CASES` has a case for `dynamics.conservation_tolerance_fixed_step` (an rk2 run at a 1 s step).
