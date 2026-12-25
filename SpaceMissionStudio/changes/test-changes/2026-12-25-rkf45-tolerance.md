## rkf45's own tolerance (RKT-1, 2026-12-25)

- `tests/test_prince_dormand.py`: `test_the_adaptive_integrators_stay_close_to_a_short_step` also runs rkf45 at 60 s, which must be within 1 m of the reference over two days (measured 0.05 m; 13.0 m at 1e-10, so it fails on the old code). New `test_an_rkf45_run_takes_its_own_tolerances`: the provenance and the build journal name the rkf45 parameters, and rkf78's parameter leaves an rkf45 run alone.
- `tests/test_config.py`: the cases for `dynamics.integrator_relative_tolerance` and `dynamics.integrator_absolute_tolerance` now run rkf78 at a 600 s step (they ran rkf45, which no longer reads them; at 60 s one rkf78 substep meets either tolerance). New cases for the two rkf45 parameters run rkf45 at 60 s.
