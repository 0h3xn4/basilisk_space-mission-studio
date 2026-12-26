## Firmware section forms (FE-1 to FE-6, 2026-12-26)

- New: `tests/gui/test_firmware_editor.py` (7 tests). Setup edits the
  build settings, bus, plant and a case with each of its lists, and
  Apply hands on a section that validates. A refused value is shown
  with its place. Cases keep their lists, and a refresh keeps edits not
  applied.
- The same file checks that the copied standard cases equal the
  standard ones and that an unchanged form hands nothing on. The SIL
  criteria page edits criteria and faults. The window applies Setup,
  and Undo takes it back.
- Changed: `tests/test_feature_access.py` keeps only `last_build` of the
  firmware fields without a form.
- Changed: `tests/gui/test_field_editability.py` names, for each
  firmware field, the form that edits it and that form's test, instead
  of the backlog item FIL-09.
