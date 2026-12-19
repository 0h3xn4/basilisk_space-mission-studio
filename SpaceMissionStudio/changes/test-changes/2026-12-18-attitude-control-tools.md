## Attitude control sizing and margin tools (2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspaces.py::test_software_holds_the_projects_and_exports_no_longer_does` | the Software area's pages are Projects, SIL runs | Projects, SIL runs, Control margins | the new page (decision ACT-8) |
| `test_run_analyses.py::_again` (helper) | no check for the sizing equations | computes `analyses.secular_torque`, `analyses.cyclic_momentum`, `analyses.secular_dipole`, `analyses.wheel_momentum_needed` and `analyses.time_between_dumps` again from their inputs | the sizing traces (decision ACT-9); the helper fails on an equation it does not know |
| `gui/test_analysis_traces.py::NOT_TRACED` | no Model analyses entry | "Weakest field of the run" of the torque-rod sheet, with its reason | the field is read from the run, not computed; the dipole's trace names it (decision ACT-9) |
| `test_chained_inputs.py::test_the_end_of_life_page_shows_the_chain_and_takes_the_edited_propellant` | stubbed `_LifetimeWorker.start`, so the worker stayed in `gui.background_threads` as running for the rest of the process | stubs `lifetime_widget.start_detached` | with the new tests the shards changed and `test_detached_workers::test_results_overview_still_shows_its_figures` ran after it in the same process and waited for a worker that never runs |
| `gui/test_model_editor_forms_undo.py::test_the_part_form_keeps_its_columns_while_the_equipment_tab_is_open` | measured the form in whatever style and font earlier tests of the worker left | takes the `app_look` fixture | with the shards moved, Windows showed a sideways scroll bar in that order, twice (it was seen once before, in the CI speed-up's first run) |
| `gui/test_thermal_solve_monitor.py::test_a_solve_shows_the_monitor_not_press_solve_and_cancel_stops_it` | the cancelled outcome's clock had to be 0:00 | any time under ten seconds (0:0N) | the clock is wall time; a loaded Windows runner took a second |

New: `test_control_gains_response.py`, `test_loop_margin.py`,
`test_control_margins.py`, `test_actuator_sizing.py`,
`test_cli_control_margins.py`, `gui/test_attitude_control_tools.py`.
