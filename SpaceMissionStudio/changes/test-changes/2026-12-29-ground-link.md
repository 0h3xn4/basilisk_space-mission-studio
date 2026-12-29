## 2026-12-29: ground link, the fields of a spacecraft

- `tests/gui/test_field_text.py`: the check that each number of a spacecraft
  has a title in the spacecraft editor leaves out `ground_link`. That section
  has a page of its own, **Scenario › Ground link**.
- `tests/gui/test_field_errors.py`: for the same reason, `ground_link` is the
  one field of a spacecraft without a place in the spacecraft editor. A new
  test shows that a problem about it opens its page.
