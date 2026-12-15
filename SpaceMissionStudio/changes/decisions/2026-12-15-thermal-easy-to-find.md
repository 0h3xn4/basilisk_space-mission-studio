## Thermal easy to find (thermal review slices R2a and R3: TH-02, TH-03, TH-11, 2026-12-15)

Burki approved wave 1 of the thermal review on its decision card
(2026-12-15 12:59 UTC). No file format and no computed temperature
changes.

- **TF-1. The thermal model is a section of the spacecraft of its own,
  "Thermal model", after "3D model" (`spacecraft_editor.TAB_TITLES`), so
  the tree has a node for it under each spacecraft.** **Why:** the tree's
  nodes are the editor's sections; a node that showed a group inside
  another section would scroll to it and still be "3D model". The group
  itself, its fields and its paths (`thermal...`) are unchanged.
- **TF-2. In orbit-only mode the section stays in the tree and says
  "Thermal needs the attitude", with "Switch to Full attitude"; the
  group stays off and hidden as before.** **Why:** the cases are solved
  on the run's attitude. The switch sets the scenario's mode (one edit,
  undone by Undo) after the click, because the new mode rebuilds the
  form that holds the button. The spacecraft editor as a dialog shows
  the reason without the button (no scenario to switch). An assumed
  attitude for orbit-only thermal (the review's later option) is not
  built.
- **TF-3. Results › Thermal is the same page as Run › Thermal, not a
  copy: the one `ThermalWidget` moves to the tab picked
  (`gui/shared_tab.py`); the other tab holds an empty stand-in.**
  **Why:** a second page would solve and hold results twice. A move is
  about 5 ms (268 widgets). While the page is in its own window, its
  placeholder moves instead. The module keeps the page's places in one
  registration, so the Thermal workspace (review slice R2) can take it.
- **TF-4. Palette: "Thermal › Edit Thermal Model of <name>" per
  spacecraft, "Thermal › Solve Thermal Model" (shows the page and
  presses Solve when it is on) and "Thermal › Thermal Results"; the
  palette ranks entries whose category starts with the first word after
  those whose name does.** **Why:** "thermal" listed six templates before
  any way to the editor (TH-02). The order of every other query whose
  matches have no such category is unchanged.
- **TF-5. Template 20 is named "20 - Sensor and wheel-motor
  temperatures", and its description points to templates 33 and 34;
  the file name stays.** **Why:** it has thermal sensors and a wheel
  motor, no thermal model (TH-11). File names are identifiers
  (`scenarios/catalog.py`). Its scenario hash and its golden file's
  headline change (`docs/changes.md`). Template 33's description names
  the new place of the heaters (its hash changes, no output does).
- **TF-6. The thermal editor's spacecraft carries the flexible solar
  arrays (`SpacecraftEditorDialog._thermal_target`).** **Why:** an array
  node's capacitance comes from the array (thread R4's follow-up); a
  cell that does not read gives no arrays rather than an error there.
