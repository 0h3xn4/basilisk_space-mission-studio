## Orbit workspace, wave 3 (ORB-6 to ORB-10, 2026-12-20)

Slices O-2, O-3 and O-4 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.4 and §7),
which the owner approved on 2026-12-19 ("All five, Budgets folded in").
They are the first wave 3 slices, so they also add the kit parts that
the other workspaces' wave 3 slices use.

- **ORB-6: End of Life and the propellant budget move; they are not
  shared.** `MainWindow.lifetime_scroll` and `budget_scroll` are pages
  of the Orbit list only; Run loses its End of Life tab and Budgets its
  Propellant tab. Command ids (`analyses.end_of_life`,
  `analyses.budget`), the page widgets and their exports stay; their
  area is "orbit". **Why:** the review's slice table ("pages move"), as
  A-1 moved the pointing budget; one place per page. The engine's
  provenance texts that say "the End of Life page" stay, so no record
  or result changes.
- **ORB-7: a borrowed section is the spacecraft form's own section,
  through `workspace_kit.SectionBorrower` and
  `ScenarioEditorWidget.section_form(name, section)`.** The page shown
  binds right after it shows; any other area gives every section back
  (`on_area_changed`); a new pick on one page picks it on every page
  and gives the old spacecraft's sections back at once; a form built
  again (Undo) binds again while its page shows. `thermal_form` is now
  `section_form(name, "Thermal model")`. **Why:** one editor per field
  (Undo, Problems, the Inspector), as the Thermal area's Model page
  (TC-07); one borrower for the five workspaces instead of five copies
  of the thermal code.
- **ORB-8: the workspaces' Results pages share the one Results Plots
  view.** `MainWindow.plots_share` (`share_plots` with no page at
  first) and `add_plots_page` give it a place on each Results page;
  `SharedTab.add_place` adds a place after the sharing began.
  `show_view(results_widget)` brings the view home first, so a "show
  the plots" from a run or a link always means Results › Plots.
  **Why:** no new plotting code (§2 of the review), one plot state; a
  workspace built later than the window's Results tabs still joins.
- **ORB-9: a workspace's Events page follows the Timeline area's run
  (`EventsPage.follow`, `EventTimelineWidget.shown_run`), read when the
  page shows.** **Why:** no run hook per workspace in
  `main_window_run.py`, and nothing is computed for a page nobody opens.
- **ORB-10: Edit orbit opens Orbit › Orbit, not the Scenario area.**
  **Why:** the borrowed section is the same editor; staying in the area
  keeps the work in one place, as Thermal's Edit thermal model does.
