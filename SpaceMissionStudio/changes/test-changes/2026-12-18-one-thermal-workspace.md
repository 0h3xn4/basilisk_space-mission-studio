## One Thermal workspace (thermal coherence review S2, 2026-12-18)

The owner's choice of slice S2 changes where three commands go and the
names of the Thermal area's pages (decisions TCW-1 and TCW-3). These
tests now expect that; none checks less than before.

- `test_workspaces.py::test_thermal_lists_each_spacecrafts_model_and_edits_it_in_the_scenario`:
  the list's titles are `thermal_workspace.PAGES`; Edit thermal model
  opens Thermal › Model with the spacecraft form's editor, not the
  Scenario area.
- `test_workspaces.py::test_thermal_analysis_is_the_shared_page_with_its_tabs_in_the_list`:
  the Results node lists the tabs but Studies; Studies is reached by its
  own node, and the breadcrumb reads "Thermal › Studies".
- `test_thermal_findable.py::test_the_palette_finds_the_thermal_model_before_the_templates`:
  the palette's entry opens Thermal › Model with the spacecraft form's
  editor.
- `test_thermal_findable.py::test_results_shows_the_thermal_page_too`:
  `show_thermal_results()` shows the page in Thermal › Results.
- `test_thermal_solve_current_model.py::test_the_window_feeds_the_editors_scenario_and_the_empty_page_buttons`:
  the empty page's Edit thermal model shows the spacecraft's editor in
  Thermal › Model.
