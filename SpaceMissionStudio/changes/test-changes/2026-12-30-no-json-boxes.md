## No JSON boxes in the forms (2026-12-30)

- `tests/gui/test_spacecraft_editor.py`: the test of the Attitude form checks
  that no JSON box is there. The round trip of parameters without a field
  also edits other fields and changes the mode to and fro. New: a mode
  without parameters shows no note about ticks and no Reset to template.
- `tests/gui/test_sensor_actuator_editor.py`: the tests that typed into the
  box open a device that has such a parameter. New: a wheel's harmonics stay
  through the form, and the JSON page changes them. Also new: the two new
  fields, and a kind that this version does not know.
- `cpp/tests/test_native_pages.py`: the devices and the mode start with
  parameters without a field, instead of typing them. Both forms must name
  the same ones and show or hide the same button.
- Removed: `test_dialog_rejects_invalid_fsw_params_json` and
  `test_item_editor_dialog_rejects_invalid_json`. The box that could hold
  text that is not JSON is gone. `tests/gui/test_json_view.py` has the same
  check for the JSON page.
