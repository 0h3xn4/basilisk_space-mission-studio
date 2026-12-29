## 2026-12-29: ground link, the window

- `tests/gui/test_workspace.py`: the scenario tree has one more page,
  "Ground link", after "Contact".
- `tests/gui/test_help.py`: `test_the_other_bundled_pages_are_the_current_pages`
  had a name for two pages. It now checks the how-to of the ground link too.
- `tests/gui/test_field_editability.py`: the fields of `ground_link` are
  edited on **Scenario › Ground link**. The test of that page is named.
- `cpp/tests/ground_link_runs.py`: the helper `Commander` moved here from
  `cpp/tests/test_ground_commands.py`, so the window's tests use it too.

No assertion was removed or made weaker.
