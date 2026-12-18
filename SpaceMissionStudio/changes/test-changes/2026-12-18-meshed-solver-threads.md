## The meshed solver stays off the BLAS thread pool (TM-10, 2026-12-18)

New in `tests/test_thermal_mesh.py`:
`test_the_kept_inverse_stays_off_the_blas_thread_pool` (a 186-node solve
with a kept inverse, `np.linalg.inv`, `solve`, `cholesky`, `lstsq` and
`pinv` switched off; it failed before the fix) and
`test_the_gauss_jordan_inverse_matches_the_exact_inverse`
(`sparse.spd_inverse` against `np.linalg.inv`).

Changed: `tests/gui/test_thermal_map.py`: the 50 ms budget of the meshed
map moved out of `test_the_3d_tab_shows_each_element_in_its_band` into
its own `test_the_meshed_map_is_made_within_the_gui_threads_50_ms`,
marked `timing`, so CI runs it alone (audit CQ-07). It failed at 63 ms in
the parallel tier of this PR's CI with every worker busy; the budget is
unchanged.
