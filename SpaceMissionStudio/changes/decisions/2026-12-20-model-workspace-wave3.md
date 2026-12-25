## Spacecraft model workspace, wave 3 (MDL-7 and MDL-8, 2026-12-20)

Slices M-3 and M-4 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.5 and §7),
approved by the owner on 2026-12-19.

- **MDL-7: Mass and drag comes right after the editor's pages, before
  Equipment list, with a picker of its own that follows the area's
  spacecraft** (the editor's, the budgets'). **Why:** the review's order
  of the work (§5.5): the model, then the values the run uses, then the
  budgets and checks.
- **MDL-8: Results is one page, not tabs: one `ModelAnalysesWidget`
  with the surface exposure and brightness tables (AW-8).** It has no
  plots or events: no plot group or event kind belongs to the model.
  **Why:** a Plots tab with no plots would be an empty page.
