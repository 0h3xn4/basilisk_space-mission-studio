## The documents match the app (2026-12-31)

- `tests/gui/test_menu_bar.py`, new:
  `test_the_user_manual_names_each_menu_item`. It failed before the change of
  the manual, with the items that it did not have.
- `tests/test_docs_navigation.py`, new:
  `test_the_page_of_the_command_line_has_every_command` and
  `test_the_examples_of_the_guides_show_the_scenario_version_of_the_app`.
  Both failed before.
- `tests/gui/test_help.py`, new:
  `test_each_picture_of_a_bundled_page_is_in_the_package`. The how-to of the
  ground link is the first page beside the manual with a picture, and
  `scripts/sync_help.py` did not copy it.
- No older test changed.
