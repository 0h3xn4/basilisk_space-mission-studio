## Mid-step eclipse and density for rkf45 (MSE-4, 2026-12-20)

- `tests/test_prince_dormand.py`: `test_dp87_and_rkf78_at_long_steps_stay_close_to_a_short_step` becomes `test_the_adaptive_integrators_stay_close_to_a_short_step`. It also runs rkf45 at 10 s, which must be within 0.5 m of the reference over two days (measured 0.06 m; 2.2 m before, so it fails on the old code). `test_dp87_and_rkf78_build_the_mid_step_environment` becomes `test_the_adaptive_integrators_build_the_mid_step_environment`: rkf45 now has the mid-step state, and rk2 is checked to have none.
- `tests/test_solar_degradation.py`: `test_a_run_degrades_the_panels_by_the_model` (an rkf45 run) scales each power sample by the degradation factor half a step after it, not a full step: with rkf45 the eclipse now reads the state at mid-step (MSE-2). It fails with the full step.
- No golden output changes: no template uses rkf45.
