## Comms workspace, wave 3 (workspaces review C-2, C-3, 2026-12-20)

Edit radio and data stays in the area (decision CW-4) and the link
budget's hint names the new page. None checks less than before.

- `test_comms_workspace.py::test_the_comms_area_is_on_the_rail_with_its_four_pages`
  is now `test_the_comms_area_is_on_the_rail_with_its_pages` (six pages,
  from `PAGES`).
- `test_comms_workspace.py::test_edit_radio_and_data_opens_the_rf_link_of_the_spacecraft`
  is now `test_edit_radio_and_data_opens_the_radio_page_of_the_spacecraft`:
  the page and its borrowed Communications section, where it checked the
  Scenario form's frequency field.
- `test_comms_workspace.py::test_the_link_budget_is_a_page_of_comms_that_the_tools_command_opens`:
  the hint names Comms › Results › Link margins, where it named Results ›
  Plots.
