## Overrides (transparency R6)

- `tests/test_build_journal.py::test_each_source_kind_is_known_and_another_is_refused`
  records the fifth source kind, `override` (decision OV-8), and still
  refuses an unknown one. Nothing is checked less.
- `tests/gui/test_field_editability.py`: the reason why the overrides
  have no Scenario form now names Run › Pipeline's **Override...** and
  its test (decision OV-18). Only the reason text changed.
