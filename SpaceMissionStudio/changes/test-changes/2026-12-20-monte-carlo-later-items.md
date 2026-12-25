## Monte Carlo "Later" items MC-L1 to MC-L3 (2026-12-20)

- `tests/test_monte_carlo_results.py`: `test_result_set_has_per_run_series_and_the_spread` lists the four new `_envelope` series of an orbit batch. New `test_an_orbit_batch_has_envelopes_of_its_altitude_and_offsets` (MC-54).
- `tests/gui/test_monte_carlo_editor.py`: new `test_a_custom_outcome_picks_its_series_from_what_the_spacecraft_records` and `test_the_scenario_editor_offers_the_series_of_its_spacecraft_to_a_custom_outcome` (MC-57). The outcome form's field is `series_combo` (was `series_edit`).
- `tests/gui/test_monte_carlo_results_widget.py`: new `test_add_cases_asks_how_many_and_offers_what_the_requirements_need`, `test_the_requirements_tab_plots_a_requirements_estimate_and_bound_against_the_cases` and, with Basilisk, `test_the_main_window_adds_cases_to_the_batch_shown_or_says_why_not` (MC-55, MC-56).
- `tests/gui/test_run_worker.py`: new `test_the_monte_carlo_worker_adds_cases_to_a_batch_or_leaves_it_as_it_was` (Basilisk; adds a case, then cancels an addition).
- `tests/test_monte_carlo.py`: new `test_the_windows_check_of_added_cases_agrees_with_add_cases_and_an_added_case_runs_again`. It fails on the old code: an added case was refused by Run this case.
