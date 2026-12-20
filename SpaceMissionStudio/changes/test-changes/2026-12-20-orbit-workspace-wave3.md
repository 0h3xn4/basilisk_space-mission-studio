## Orbit workspace, wave 3 (workspaces review O-2 to O-4, 2026-12-20)

End of Life and the propellant budget moved to the Orbit area (decision
ORB-6) and Edit orbit stays in the area (ORB-10). None checks less than
before.

- `test_budgets_area.py::test_the_budgets_area_follows_results_with_its_four_pages`
  is `test_the_budgets_area_follows_results_with_its_power_page`: Budgets
  has Power only, and Analyses › Budget opens Orbit › Delta-V and
  propellant.
- `test_budgets_area.py::test_the_go_menu_palette_and_breadcrumbs_name_each_page`:
  the palette has Go to > Orbit > Delta-V and propellant, not Go to >
  Budgets > Propellant.
- `test_budgets_area.py::test_the_exports_page_says_where_the_propellant_budget_is_copied`
  and `test_shell.py::test_the_breadcrumbs_say_where_the_window_is`: the
  new place, "Orbit › Delta-V and propellant" (the breadcrumb starts
  with the area's title, "Orbit and lifetime").
- `test_orbit_workspace.py::test_the_overview_buttons_open_the_orbit_the_estimates_and_monte_carlo`:
  Edit orbit shows Orbit › Orbit with the spacecraft's own form section;
  Open lifetime and Open propellant budget stay in the Orbit area.
- `test_orbit_workspace.py::test_the_orbit_area_sits_after_budgets_with_ctrl_shift_2_and_its_two_pages`
  is `..._and_its_pages`: the list has the seven pages, and Results
  has its Plots and Events nodes.
- `test_form_grid.py`: the docstrings name Orbit › Lifetime and disposal.
