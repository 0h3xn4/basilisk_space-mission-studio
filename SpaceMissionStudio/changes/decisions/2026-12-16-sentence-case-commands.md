## UXP-8 Command names in sentence case (2026-12)

The owner took the UX/UI review's recommendation: one case style for
every action, and one name for each action.

- **What changes:** the label of every command that does something
  (59 of 103), the buttons with the same action ("Edit sources", "Find
  compilers", "Prepare a SIL run", "Remove operations section", "Edit
  thermal model"), the own-window texts ("Open <view> in own window",
  "Bring back", "Show window") and every place the manual, the guides,
  the reference pages, `docs/DESIGN.md` and `docs/ui/UI_OVERHAUL_PLAN.md`
  name them. Mnemonics keep their letter; IDs, shortcuts, order and
  categories do not change.
- **What keeps its capitals:** names of places and documents, because
  they are the titles on the screen the command opens (Design Checks,
  End of Life, 3D Model..., Reference Data..., Change History..., User
  Manual, How SpaceMissionStudio Computes), menu and submenu names (Own
  Windows, Time Cursor), and proper names (Monte Carlo, Walker, CCSDS,
  OEM, ROE, SIL, PDF).
- **Not changed:** the records of past releases (CHANGELOG, HISTORY,
  DECISIONS, the audits) say what the names were then; a template's
  description text (template 44 names "Open Monte Carlo Results...")
  stays, as template files are kept byte-identical; it reads the same
  apart from case.
- **One name for one action:** Results › Thermal's empty page said "Open
  the thermal model" for what the Thermal area calls "Edit thermal
  model"; both say "Edit thermal model" now.
