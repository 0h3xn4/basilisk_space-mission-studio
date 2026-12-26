## Overrides (transparency R6)

- `tests/test_build_journal.py::test_each_source_kind_is_known_and_another_is_refused`
  records the fifth source kind, `override` (decision OV-8), and still
  refuses an unknown one. Nothing is checked less.
- `tests/gui/test_field_editability.py`: the reason why the overrides
  have no Scenario form now names Run › Pipeline's module inspector and
  its tests (decisions OV-18, OV-22 and OV-23). Only the reason text
  changed.
- `tests/gui/test_dialogs_fit_the_screen.py`: `_FACTORIES` has the four
  override dialogs, so they are checked on a 1280 x 720 screen like every
  other dialog. Nothing is checked less.
