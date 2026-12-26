## System Budget Studio merge, phases 2 to 7 (B-27 to B-40, 2026-12-26)

- New `tests/test_power_modes.py`: the load of each system mode with and
  without margins, the hold power, a mode change in the Mission Sequence,
  the battery of such a run, unknown loads, loads counted twice, renamed
  modes. New `tests/test_link_tables.py`: the published Eb/N0 values
  against calculations of their own, the loss between and below the rows,
  the margin of a run, the gate of the data downlink, refusals and
  findings. New `tests/test_budget_report.py`: the figures against the
  budgets' modules, unknown numbers, the three formats and the command.
- `tests/test_operations_flight.py`: the planner's load with hold powers
  equals the resource model's load of the finished plan.
- `tests/gui/test_power_workspace.py`, `test_mission_sequence_editor.py`,
  `test_comms_workspace.py`, `test_ccsds_gui.py`: new tests for the bus
  load panel, the mode step, the Eb/N0 and attenuation page, and the
  report's menu command.
- `tests/budgets_fixtures.py`, `tests/test_budgets_schema.py` and
  `tests/test_pointing_budget_schema.py` name version 4 of the `budgets`
  section where they named version 3. The refused newer version is now 5.
- `tests/data/scenario_hashes.json`: the hashes of templates 03, 23, 26
  and 38, whose `budgets` section saves as version 4. The golden files
  are unchanged.
- `tests/gui/test_reports_and_settings.py`: the page of the exports has
  one more row, "Budget report", so the test expects 27 rows, not 26.
- `tests/gui/test_field_editability.py`: two pages more, Power › Power
  modes and Comms › Eb/N0 and attenuation, change each new field through
  its widget. The list of the fields without a form has three new fields,
  each with the test that proves it.
