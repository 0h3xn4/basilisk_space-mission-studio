## The meshed solver stays off the BLAS thread pool (TM-10, 2026-12-18)

New in `tests/test_thermal_mesh.py`:
`test_the_kept_inverse_stays_off_the_blas_thread_pool` (a 186-node solve
with a kept inverse, `np.linalg.inv`, `solve`, `cholesky`, `lstsq` and
`pinv` switched off; it failed before the fix) and
`test_the_gauss_jordan_inverse_matches_the_exact_inverse`
(`sparse.spd_inverse` against `np.linalg.inv`). No test changed.
