## The Budgets area folded in (X1-1 to X1-6, 2026-12-20)

Slice X-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, decision D-4),
approved by the owner on 2026-12-19.

- **X1-1: the Power area owns the power budget page.** Until now it
  borrowed the Budgets area's page (decision PWR-4). With no Budgets
  area, the page has one home. The window's **Copy as CSV**
  (`budgets.copy_csv`, `Ctrl+Shift+C`) copies the budget page shown: the
  equipment list or mass budget on Spacecraft model, the pointing budget
  on Attitude, the power budget on Power. Elsewhere it shows Power ›
  Power budget, as it showed the Budgets area, and copies nothing.
- **X1-2: `Ctrl+5` goes to Spacecraft model, the first subject area.**
  **Why:** the key was the Budgets area's, and the model area holds the
  equipment list and the mass budget, which were its first pages.
  `Ctrl+Shift+1` is free.
- **X1-3: Results › Model Analyses is removed, not kept beside the
  areas.** Each table is on its subject's Results page (AW-8, PWR-10,
  CW-4, MDL-8). The `model_analyses` export saves from Spacecraft model ›
  Results, which writes the whole report as before.
- **X1-4: the Power area fills its pages by the Model and Attitude
  areas' rule:** when it is the area in the window's stack, the window
  shown or not, and again when the area changes. **Why:** one rule for
  every subject area; the Budgets area had it.
- **X1-5: the Power area's list starts at its least width (170 px).**
  **Why:** the power budget's tables had the Budgets area's whole width.
- **X1-6: at 1280 x 720 with the Inspector open, the table of the items
  on Power › Power budget may scroll sideways.** Its twelve columns need
  about 790 px, and the page beside the list and the Inspector has about
  720. No heading is cut and no number is elided; without the Inspector
  no table scrolls. The totals and buses tables fit, with each unit on
  its own line. **Why:** the other ways (no list, smaller type, hidden
  columns) cost more than a sideways scroll in a narrow window.
