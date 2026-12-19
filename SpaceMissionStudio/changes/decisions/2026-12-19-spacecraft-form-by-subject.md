## The spacecraft form cut by subject (workspaces review W0-1, 2026-12-19)

Burki approved the cut with the workspaces review's card ("All five,
Budgets folded in", decision D-3). The sections and their groups are the
review's table (`reviews/workspaces-2026-12.md` §5.0).

- **SF-1. One build step per section, in an order of their own.** The
  sections are built Orbit, Mass and drag, Sensors and actuators,
  Attitude, Navigation, Power, Communications, Orbit control and
  propulsion, 3D model, Thermal model; the tabs show the review's order.
  Showing a section builds the ones before it in the build order.
  Rationale: Attitude reads the inertia (Mass and drag) and the wheels
  (Sensors and actuators), and each page stays complete when it is built,
  so `section_built` still comes once per page.
- **SF-2. Comms pointing refreshes the Attitude hint.** It is built after
  Attitude; until then the hint takes it as off, and it refreshes the
  hint when it is built and when it is ticked. The hint now names
  "Comms pointing (Communications section)". Rationale: comms pointing
  is a subject of Communications in the review, and the hint keeps the
  link to the FSW mode it replaces.
- **SF-3. Name stays on Orbit, the first section.** Dry mass goes to Mass
  and drag. Rationale: the page opens on Orbit, and a problem with the
  name opens the first section as before.
- **SF-4. Orbit only hides comms pointing and the navigation errors.**
  They were on the hidden Attitude control section; their sections are
  shown in Orbit only now, so the groups are hidden (and stay off) there.
  Power shows "Power needs the attitude" with **Switch to Full attitude**,
  as Thermal model does (TH-03). Rationale: no section is a blank page,
  and nothing that Orbit only cannot run becomes visible.
- **SF-5. Magnetic momentum management goes with momentum dumping to
  Attitude.** The review's table names only momentum dumping; the two are
  the alternatives for unloading the wheels. The gravity-gradient tick
  stays in the inertia group (Mass and drag). Rationale: one place for
  wheel unloading; the inertia group is where the torque's input is.
- **SF-6. The places in texts follow the sections.** Tooltips, messages,
  the flight-software export's TRACEABILITY.md, the bundled templates'
  descriptions (07, 23, 26, 27) and the user manual name the new
  sections. `tests/test_place_names.py` now also rejects the old section
  names. The golden files do not change (the descriptions are not in
  them).
- **SF-7. The spacecraft dialog is at most 90 % of the screen wide.** Ten
  tabs make the tab bar about 1020 px; past that width the bar scrolls.
  Rationale: the dialog still opens with every tab label in view on a
  1280 px screen, and never wider than the screen.
- **SF-8. The form grid counts a widget in the label column that is no
  label.** The orbit's anomaly choice (a drop-down in the label column)
  is wider than the Orbit page's labels; the grid could not widen it, so
  Name and the orbit's fields started at two x
  (`test_form_grid::test_the_fields_of_a_page_start_at_one_x`). On the
  old "Orbit / mass" page a longer label hid this. Rationale: the column
  must hold what is in it; the fix is in `FormGrid.column_x`.
- **SF-9. Five thermal help labels are cut to 160 characters.** With
  Thermal model as the last section, `test_label_text` walks the thermal
  editor's tabs while they are shown and found five help labels of 187 to
  302 characters (Faces, Cases, Solver margins and ray tracing, Mesh).
  They are shorter now, the longest notes as two or three lines of their
  own. Rationale: the design rule the test keeps (no cramped help
  paragraphs); the words keep their meaning.
- **SF-10. The saved-text and scenario hashes of templates 07, 23, 26
  and 27 are recorded again** (`tests/data/scenario_hashes.json`, 8
  values). Only their descriptions changed (SF-6); the description is a
  part of the saved text and of the scenario hash. No golden file holds
  the hash. Rationale: as for template 32's description in PR 513.
- **SF-11. The Orbit control and propulsion builder is split in three**
  (`_build_propulsion_section`, `_build_keeping_groups`,
  `_build_formation_groups`), so it stays under the complexity limit
  C-7 (15). The Power builder's old baseline entry (18) is gone: it now
  scores 2. Rationale: C-7 counts the whole builder; the split keeps the
  group order on the page.
- **SF-12. Orbit › Edit orbit opens the form's "Orbit" section by its
  name** (`orbit_workspace.OrbitWorkspace.open_orbit`), no longer the
  first section whose name starts with "Orbit", which PR 520 used while
  the section was still "Orbit / mass". Rationale: "Orbit control and
  propulsion" also starts with "Orbit".
