## Project material library (ML-06, 2026-12-25)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 11 instead of 10, because version 10 is now read (decision ML-06). The rule and its message are unchanged.
- `tests/gui/test_dialogs_fit_the_screen.py`: `_FACTORIES` gets an entry for the new `MaterialLibraryDialog`, as `test_every_dialog_class_is_checked` asks for each new dialog. No check changes.
