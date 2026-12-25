## Firmware in the loop: the Firmware page (FT-1 to FT-9, 2026-12-25)

No test checks less than before.

- New: `gui/test_firmware_page.py`. The empty state, the Source tab with
  each file's hash, and a relative folder before the save. Build then
  Run Tests with the report, its plot, Export Evidence... and Open
  Report.... The attitude project without bench cases, and a report that
  cannot be read.
- `gui/test_workspaces.py`: Software has three pages, and the palette's
  Firmware commands show the page. A scenario opened in the window shows
  its project on the page.
- New in `gui/test_scenario_editor.py`: the firmware section survives
  the editor. It failed before the fix.
- `test_feature_access.py`: seven firmware fields came off the list of
  fields without a form field, since the page names them. `fil build`,
  `fil test` and `fil report` are OK rows now.
