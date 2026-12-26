## Pointing error budget scope D (2026-12-20)

- `tests/test_pointing_budget.py`: new `test_the_temporal_index_over_a_batch_is_the_worst_runs_own_value`, `test_the_ensemble_and_mixed_indices_over_a_batch`, `test_crashed_runs_count_as_not_meeting_and_a_run_without_the_series_is_not_judged`, `test_a_batch_index_without_its_inputs_says_why`, `test_the_batch_indices_of_a_spacecraft_round_trip_through_the_summary` and `test_a_run_keeps_its_errors_strided_to_the_summarys_samples` (PE-38 to PE-41).
- `tests/test_budgets_import_and_cli.py`: new `test_the_budgets_command_prints_the_pointing_errors_over_a_monte_carlo_batch` (PE-42).
- `tests/gui/test_budgets_pointing.py`: new `test_the_errors_over_the_monte_carlo_batch_shown_stand_beside_the_budget` (PE-43).
- `tests/test_monte_carlo.py`: new `test_a_batch_with_a_pointing_budget_keeps_each_runs_attitude_error_and_added_cases_join_it` (Basilisk; PE-38).
