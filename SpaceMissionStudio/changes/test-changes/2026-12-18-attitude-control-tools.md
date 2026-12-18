## Attitude control sizing and margin tools (2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspaces.py::test_software_holds_the_projects_and_exports_no_longer_does` | the Software area's pages are Projects, SIL runs | Projects, SIL runs, Control margins | the new page (decision ACT-8) |
| `test_run_analyses.py::_again` (helper) | no check for the sizing equations | computes `analyses.secular_torque`, `analyses.cyclic_momentum` and `analyses.secular_dipole` again from their inputs | the sizing traces (decision ACT-9); the helper fails on an equation it does not know |

New: `test_control_gains_response.py`, `test_loop_margin.py`,
`test_control_margins.py`, `test_actuator_sizing.py`,
`test_cli_control_margins.py`, `gui/test_attitude_control_tools.py`.
