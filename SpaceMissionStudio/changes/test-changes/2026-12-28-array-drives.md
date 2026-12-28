## Solar array drives on eight more templates (2026-12-28)

New tests in `tests/test_scene3d.py` (decision SAD-13):

- The wings face the Sun in a run without attitude.
- A live view shows the same as the finished run.
- Only a satellite with wings on drives is drawn like this.

New tests of the fix for joints that name a solar array. One is in
`tests/test_operations_geometry.py`, one in
`tests/gui/test_spacecraft_editor.py`. Both fail without the fix.

Changed on purpose (decision SM-12), with the new results of the owner's
decision "All of them":

- `tests/test_satellite_models.py`: the equipment lists of 03 and 26 have
  the drives, and the mass of the wings counts as part of the dry mass.
- `tests/test_control_margins.py`, `tests/test_cli_control_margins.py` and
  `tests/test_control_gains_response.py` take template 06 as a rigid body
  of 1 kg·m². Its wings turn and flex now, so the tests take them off
  first. What they check is unchanged.
- `tests/test_operations_attitude_resources.py` has new tests of the power
  of solar arrays in a plan (decision SAD-14). One compares it with a run.
  `test_energy_follows_the_power_budget_s_equation` counts the wings and
  the drives of template 26.
- `tests/test_template_claims.py` has the new numbers of the descriptions
  of 03, 26, 35, 36, 48 and 52.
- `tests/test_energy_balance.py` and `tests/gui/test_power_workspace.py`:
  the drives need 4 W, so template 26's power budget and the loads that
  the tests set against it are higher. The panel on its bus is 0.09 m².
  What they check is unchanged.
- `tests/test_link_tables.py`: one test takes template 26 with its own
  integrator, because rk2 is refused for wings that flex. That test does
  not run the template, only a scenario of its own.
