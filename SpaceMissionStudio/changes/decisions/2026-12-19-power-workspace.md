## Power workspace (PWR-1 to PWR-6, 2026-12-19)

Slice P-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.2 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19. The area is
built from the workspace kit (`gui/workspace_kit.py`, decisions WSK-1 to
WSK-6).

- **PWR-1: Power budget shows the Budgets › Power page itself, shared
  (`gui.shared_tab.SharedTab`), not moved out of the Budgets area.** The
  page moves to the area that shows it, as the thermal page does between
  Run, Results and Thermal. Back in Budgets, that area fills it for its
  own spacecraft again. **Why:** one widget and one computation. The
  Budgets area stays whole until slice X-1 removes it, with its tests
  and documents, in one step. The sibling slices that move Pointing,
  Equipment and Mass do not edit the same lines of `budgets_area.py`.
- **PWR-2: Power modes is read only.** It lists the power side of the
  equipment list (each powered item's power modes and the system modes
  that use each one); **Edit equipment list** opens Budgets › Equipment.
  **Why:** one editor of the equipment list; slice M-1 moves that editor
  to the Spacecraft model area.
- **PWR-3: the Overview computes nothing new.** Its figures are the
  spacecraft's own fields, `analyses.power_budget` (Power budget's bold
  duty-cycle average row) and the last run's recorded series. The lowest
  charge is a percentage of the battery capacity of the spacecraft as
  run. The eclipse share counts each sample in shade (illumination factor
  below 1) from midway after the sample before it. It counts to midway
  before the next sample, the rule of the eclipses in `engine.events`. **Why:** the same numbers
  as Results › Overview and Power budget, with no second model.
- **PWR-4: while the Power page is in the Power area, its Copy as CSV is
  the area's own (no shortcut); the Budgets area's Copy button is hidden
  there.** `PowerPage.copy_button` names that button. **Why:** the
  Budgets area's Copy copies the page that area shows and shows the area
  first, so in the Power area it jumped away. `Ctrl+Shift+C` stays the
  Budgets command it is.
- **PWR-5: Edit power system opens the spacecraft's power fields in the
  Scenario area** (`ScenarioEditorWidget.show_field` with the path
  `power`). **Why:** slice P-2 borrows the Power section into the area
  once W0-1 has cut it out of "Power / propulsion / link budget"; until
  then the fields are only there.
- **PWR-6: the window side is in `gui/main_window_power.py`**
  (`build_power_area`, `add_power_area`). The breadcrumbs name the page
  of any workspace area (`Workspace.current_path`), not only of Thermal
  and Software. **Why:** `main_window.py` gains four short lines,
  next to the ones the other wave 2 slices add, and no branch per area.
  The pages fill only while the area shows (decision B-23).
