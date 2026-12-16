## UX/UI review and polish (2026-12)

The owner asked for a review of the whole interface against a list of
principles (order and restraint, one grid, one accent, WCAG AA, one icon
style, units beside values, short motion, visible state, consistent
names), with the fixes in order of visible impact and no change of
function. 138 screenshots of the light theme at 1440 x 900 (the screen
harness) were the base.

- **UXP-1 Spacing only from the tokens.** 47 layout calls in 12 modules
  set a bare pixel gap, 18 of them off the 4 px grid (2, 6, 10, 14 and
  26 px). Each now takes `theme.SPACE` or the new
  `theme.FORM_SPACING` (`label` 12 px, `row` 8 px, the values Settings
  and the link budget window already used). Off-grid values go to the
  nearest step that keeps the old look: 6 to 8 between rows and inside
  banners, 10 to 12 between sections and 8 inside a list, 14 to 12, 2 to
  4. The top bar's vertical margin goes from 6 to 4 px, so the bar stays
  compact. The vector row of a parameter form is indented by its check
  box's indicator and gap (style metrics), not by 26 px. Rationale: one
  change in `typography.py` now moves every page, and
  `tests/gui/test_design_rules.py` keeps it so.
- **UXP-2 Result cards align their content to the top.** A card is as
  tall as its row; its content was centred, so a one-line label started
  lower than a two-line one beside it. The value and its unit share a
  baseline (they were bottom-aligned, so the smaller unit dropped like a
  subscript).
- **UXP-3 16 px icons in the Mission Sequence list** (it drew 18 px),
  from `ICON_SIZE["ui"]`.
- **Not changed, for the owner to decide:** the six type sizes of the
  design rules (the brief asks for two or three); Title Case command names
  beside sentence-case buttons; the four export buttons on Results ›
  Plots; the Inspector shown empty on pages without fields; the diverging
  RdBu scale for absolute temperatures. The pull request lists each with a
  recommendation.
