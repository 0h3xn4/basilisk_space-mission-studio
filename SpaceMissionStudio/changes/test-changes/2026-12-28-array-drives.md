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
- `tests/golden_capture.py`: the wheel speeds of template 26 may differ
  by 1e-5 of their scale, not 1e-6, as those of 23, 27, 33 and 51. Its
  wings flex now, which makes last-digit differences larger. One wheel
  speed moved by 2.39e-6 with OpenBLAS's kernels for a processor without
  AVX-512.
- `tests/golden_capture.py` also has two floors for numbers that are close
  to zero. The hinge rate of template 48's wing may move by 5e-8 rad/s.
  At rest it moved by 5.6e-9 rad/s between the two kernels. A number of a
  thermal analysis may move by 2e-9. One heat flow moved by 1.6e-10 W.
  A new test in `tests/test_golden_outputs.py` checks both floors. The
  other templates of this change pass with both kernels.
- `tests/golden_capture.py`: template 48 has the limit of template 51 on
  another C++ library, 5e-4 of the scale. One commanded dipole moved by
  4.1e-5 of its scale on Windows.
- `tests/test_stock_models.py` takes the centre of mass of the body and
  its solar arrays together. The body of template 48 balances its single
  wing, so its own centre is 39 mm to the other side.
- New test `test_a_slow_recording_warns_unless_every_array_follows_the_sun`
  in `tests/test_scenario_explainer.py`.
- New test `test_a_model_in_use_stays_when_other_models_fill_the_cache` in
  `tests/test_satellite_models.py`. Without the fix,
  `test_one_round_of_checks_derives_and_places_each_model_once` failed
  after certain other tests.
