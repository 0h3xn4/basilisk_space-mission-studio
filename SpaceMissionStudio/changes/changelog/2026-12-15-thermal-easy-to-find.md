### Added

- **Thermal analysis is easy to find** (thermal review TH-02, TH-03,
  TH-11). Each spacecraft has a **Thermal model** node in the scenario
  tree (Scenario › Spacecraft › name › Thermal model), its own section
  with the thermal editor, which was at the bottom of the 3D model
  section. In Orbit only mode that section says that thermal needs the
  attitude and offers **Switch to Full attitude** (Undo goes back). The
  command palette has **Thermal › Edit Thermal Model of** each
  spacecraft, **Solve Thermal Model** and **Thermal Results**; typing
  `thermal` lists them before the templates. **Results › Thermal** shows
  the same page as Run › Thermal: the one page moves to the area you
  open. Template 20 is now "Sensor and wheel-motor temperatures" and
  points to templates 33 and 34. The thermal editor now knows the
  flexible solar arrays, so their nodes can show a capacitance.
