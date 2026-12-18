## CI test shards by measured time (CI-5, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_shards.py::test_each_test_is_in_exactly_one_shard` | `shard_of` gives each node ID one shard of 1 to 4 | `test_each_test_is_in_exactly_one_shard_whatever_the_order`: `shards.split` gives each node ID one shard of 1 to 6, none empty, the same for any order of the IDs | the split is made from measured times now (CI-5); `shard_of` is gone |
| `test_shards.py::test_the_shards_of_a_run_split_its_tests_without_overlap_or_loss` | 2 shards disjoint, union the whole run | 2 and 3 shards, disjoint and complete | checks more |
| `test_template_claims.py::test_34_the_wings_turn_with_the_run_and_the_monte_carlo_keeps_the_battery_in_range` | one test: the run, the three cases, the 20-run Monte Carlo, then the 20 runs solved again and compared | two tests with the same checks: `test_34_the_wings_turn_with_the_run_and_every_case_keeps_the_battery_in_range` (run and cases) and `test_34_the_hot_case_monte_carlo_keeps_the_battery_under_its_limit_and_repeats_by_seed` (Monte Carlo); the repeat solves the first two runs again (`sweeps.monte_carlo` with `runs=2`) and compares them with the first two rows | the draws are made in run order from the seed, so two runs check the same thing, and the full check is `test_thermal_studies.py`'s; 25 min in one test before, 11 and 5 min side by side after (decision CI-5) |
| `gui/test_trace_affordance.py::test_ctrl_shift_i_explains_the_focused_card_and_go_to_opens_a_parameter` | `card.setFocus()`, then waits for the focus | makes the window active first (`qtbot.waitActive`), then gives the card the focus; a failure names the active window, focus widget, popup and modal | the focus goes only to a widget of the active window; develop run 50335094449 found the window not active once (5 s timeout) |

New: `test_shards.py::test_the_shards_end_near_the_same_total`,
`test_the_long_tests_start_first_and_the_rest_keep_their_order`,
`test_a_group_split_on_its_own_reaches_every_shard`,
`test_the_durations_file_lists_both_platforms_from_a_second_up`,
`test_a_run_records_each_tests_seconds`;
`test_crash_evidence.py::test_a_failed_test_is_reported_with_the_tests_its_process_ran_before_it`;
`gui/test_dialogs_fit_the_screen.py::test_a_dialog_fits_after_an_earlier_test_left_a_sheet_over_plain_fusion`.
