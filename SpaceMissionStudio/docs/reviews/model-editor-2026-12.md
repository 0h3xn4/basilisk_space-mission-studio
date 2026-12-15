# 3D model editor: review and roadmap (December 2026)

Review of the Space Mission Studio 3D model editor after critical feedback
from CAD and mechanical engineers ("poor UX, not feature-rich, not flexible
enough"). This is a review only: no code changed.

- Code reviewed: `develop` at `a7f5324` (2.26.0 plus PR #449).
- Run: the real GUI, offscreen (Qt `offscreen`, software WebEngine), Linux,
  light theme, 1920x1080 and 1280x736. Templates 28 (octagonal bus) and 43
  (cylinders, spheres and a mesh), an empty model, and a generated
  389k-triangle `.obj`.
- Screenshots: `model-editor-2026-12/*.png` next to this file. Probe
  scripts and raw results: `model-editor-2026-12/probes/`.
- Not covered: Windows and macOS, high-DPI scales (the visual comfort audit
  VC-01..14 covers those), the IDM-CIC import dialog in depth.
- Running in parallel: thread "Give every scenario a real spacecraft 3D
  model" (branch `claude/project-thread-dajdjd`) adds `model3d/stock.py`
  and changes `tests/gui/test_model_editor.py` and 47 templates. Fix
  slices below that touch the editor should start after that PR merges.

## Summary

The engine under the editor is solid: exact mass properties for every
shape and for closed meshes, facets from geometry, stowed poses, mounted
equipment with fields of view, a launcher envelope, ray-cast analyses,
and a clean `derive()` / `apply()` split. The editor on top of it is a
form editor with a 3D preview. That is what the CAD engineers react to.

The five problems that matter most:

1. **No undo, and Delete is instant** (ME-02, high). Deleting the 232 kg
   bus took the model from 300 kg to 68 kg with no question, and Ctrl+Z
   did nothing. The editor has no keyboard shortcut at all.
2. **Typed units are silently dropped** (ME-01, high). Typing `12 mm` in a
   length field gives 12 m. CAD engineers think in millimetres.
3. **Placement is arithmetic, not CAD** (ME-05, ME-06, high). A part is
   placed by its bounding-box centre and three 3-2-1 Euler angles. No
   picking in the view, no snapping, no "place against this face", no
   measure. Even the new stock-model code needs a 12-entry table of
   Euler angles to turn a panel onto a face.
4. **Form bugs that look broken** (ME-03, ME-04, medium/high). With the
   Equipment tab open, the part form's fields vanish off to the right;
   after the first part, the form loses its unit suffixes and right
   alignment.
5. **One format, flat list** (gap analysis). Import is `.obj` only (plus
   IDM-CIC); there is no STEP, STL or glTF, no assemblies or groups, and
   no articulation beyond one stowed pose.

**Recommended first wave** (no file format change, no change to
simulation results): fix the form bugs and add undo/redo with safe
delete (slice S1+S2), unit-aware number entry (S3), and picking plus
standard views and a facet-normal overlay in the 3D view (S4). Then the
placement tools, measure and the mass report (wave 2), then STL/glTF and
STEP import and assemblies (wave 3), then articulation and per-face
optics shared with thermal (wave 4).

## 1. Inventory: the editor today

### 1.1 Data model (`schema/model.py`, saved in the scenario file)

`spacecraft[i].model` is a `SpacecraftModelConfig`:

| Item | What it holds |
|---|---|
| `parts` | `ModelPartConfig`: name (unique), shape, `dimensions_m`, `sides` (prism, 3..64), `segments` (cylinder/cone/sphere, 8..256), `mesh_index` + `mesh_group` (mesh parts), `position_b_m`, `rotation_deg` (roll, pitch, yaw, 3-2-1), `scale` (mesh only), `color`, `visible`, `mass_kg`, `distribution` (solid/shell), `counts_toward_mass`, `in_surface_model`, `excluded_faces`, `drag_coeff`, `specular_coeff`, `diffuse_coeff`, `material`, `maturity`, `subsystem`, `source_id` |
| `meshes` | `ModelMeshConfig`: path (relative to the scenario), SHA-256, `units` (m, mm, cm, in), `up_axis` (z, y) |
| Mass source | `mass_properties_source`: computed, typed or imported; `mass_properties` (mass, CoM, 3x3 inertia about the CoM, source file and hash) |
| Switches | `apply_mass_properties`, `apply_facets` |
| Analyses | `equipment` (mounted items: camera, antenna, thruster, star tracker, sun sensor, solar cell, radiator, unit; mount on a part, FoV, Sun/Earth/Moon exclusions, plume, mass, thrust), `stowed` (one pose per part), `face_properties` (material and coefficients per face group, primitives only), `materials` (own materials: density, melting point, heat of fusion, specific heat, emissivity, absorptance, AO erosion yield), `mass_budget` (policy, system margin, limit), `launcher` (cylinder/box/profile envelope, CoM limits) |

### 1.2 Geometry and mass (`model3d/`, pure numpy)

| Module | Role |
|---|---|
| `shapes.py` | Six primitives: box, prism (regular n-gon), cylinder, cone, sphere, panel. Each centred on its bounding box. Closed meshes for drawing, outer faces for facets, exact analytic mass properties (curved shapes use the true curved values, not the drawn polygon) |
| `geometry.py` | `Mesh`, `rotation_matrix` (3-2-1), transform, weld, closed check |
| `mass_properties.py` | Solid and shell integrals for meshes, `placed`, `combine` about the CoM |
| `obj_io.py` | Wavefront `.obj` read (v, f, o/g, usemtl + `.mtl` Kd colour; 50 MB, 1M triangles) and write |
| `mass_import.py` | Mass properties from JSON or CSV (about the CoM or the origin, tensor or integral products) |
| `surfaces.py` | Faces to facets, mesh faces grouped by plane, projected areas; `MAX_FACETS = 200` |
| `equipment.py` | Mounted items, their poses (deployed/stowed) and point masses |
| `origin.py` | Move the body origin and everything that refers to it |
| `raycast.py` | Ray casting for blinding, obstruction, shading, exposure |
| `model.py` | `derive()` (never raises; errors and warnings per part), `apply()`, `stale_fields()`, `principal_axes()`, `obj_groups()` for export |

### 1.3 How a model feeds the simulation

- `model3d.model.apply()` writes four spacecraft fields: `dry_mass_kg`
  (model mass plus flexible array masses), `center_of_mass_b_m`,
  `inertia_kg_m2` and `facets` (not in orbit-only runs). The engine,
  Monte Carlo and long runs read only those fields, exactly as if typed.
- `stale_fields()` flags fields that no longer match the model;
  `validate` and the CLI `model` command report it.
- Facets go to Basilisk's `facetDragDynamicEffector` and
  `facetSRPDynamicEffector`. No inter-part shading in the facet forces.
- Flexible solar arrays are separate `SolarArrayConfig` hinged bodies;
  model parts drawn for an array should have `counts_toward_mass` off.
- Other consumers: thermal geometry (`thermal/geometry.py`: nodes,
  facets and contacts from parts), the model analyses (blinding,
  obstruction, disturbance torques, array shading, exposure,
  brightness), design checks, re-entry, the launcher fit, Results › 3D
  View, and the Explain badge.
- Burki's decision of 2026-12-15 (stock models thread): models drive the
  geometry. So any editor change that alters derived values changes
  results for every template once the stock models land.

### 1.4 The GUI (`gui/model_editor_dialog.py`, 1,316 lines)

- Opened from the Scenario header (**3D Model**), Tools › 3D Model..., or
  a spacecraft's 3D model page. Non-modal window, one per spacecraft;
  OK validates and applies, Cancel asks when changed; main-window
  Edit › Undo reverts a whole OK.
- Left: flat parts list; **Add** menu (six shapes), **Import .obj...**
  (unit, up axis, copy beside the scenario), **Duplicate**, **Delete**,
  **Import IDM-CIC model...**.
- Middle: the selected part's form (name, shape, dimensions, sides or
  segments, position, rotation, scale, colour, shown; mass, spread,
  counts; surface faces, Cd, specular, diffuse, per-face table;
  material, maturity, subsystem).
- Right: `ModelViewWidget`, a Plotly `Mesh3d` scene in a
  `QWebEngineView`: drag to orbit, scroll to zoom, body axes, CoM marker,
  equipment cones; the selected part opaque, the others faded.
- Bottom tabs: Mass properties (computed/typed/imported, result sheet,
  inertia matrix, principal axes), Surfaces (facet count, area,
  projected areas), Equipment, Stowed, Materials, Budget and launcher,
  Use (apply switches, export `.obj`).
- Every edit re-derives the whole model 150 ms after the last change,
  on the GUI thread.

### 1.5 Formats and CLI

| Direction | Formats |
|---|---|
| Import geometry | Wavefront `.obj` (+ `.mtl` colours), IDM-CIC `.idm` (CNES) |
| Import mass properties | JSON, CSV |
| Export geometry | Wavefront `.obj` + `.mtl` (body frame, metres, +z up), visible parts only |
| CLI | `model` (list, check), `model --apply`, `model --export-obj`, `idm-info`, `idm-import` |

## 2. UX findings

Format per the project rules (human factors: affected task, likely
error, consequence). Severity reflects the consequence for a CAD or
mechanical engineer building a flight model. File and line refer to
`SpaceMissionStudio/` at `a7f5324`.

### ME-01 Typed units are dropped: "12 mm" becomes 12 m

- **Severity:** high
- **Where:** `spacemissionstudio/gui/widgets.py:439-473`
  (`PreciseDoubleSpinBox._number_part`, `validate`); every length field
  of the editor (`model_editor_dialog.py:107`, `_spin`).
- **Confirmed:** reproduced (`probes/probe3_units.py`): typing
  `12 mm` into a metre field gives the value 12.0 and the text
  `12.000 m`. The validator rejects the keystrokes " mm" one by one,
  without a sign, and keeps "12".
- **Task:** enter a part size or position from a drawing in millimetres.
- **Likely error:** type the drawing value with its unit, or without
  converting.
- **Consequence:** a part 1,000 times too large or too far out; the mass
  properties and facets change by orders of magnitude. The range check
  (0.001 to 1000 m) does not catch it. With models driving the geometry,
  this goes straight into the run.
- **Fix:** accept a unit after the number in length, angle and mass
  fields (`mm`, `cm`, `m`, `in`, `ft`; `deg`, `rad`; `g`, `kg`) and
  convert it; show a red field and a tooltip for an unknown unit instead
  of swallowing keys. Optional: a length display unit (m or mm) for the
  editor, kept in settings. The field widget is shared by every form, so
  this changes behaviour app-wide (ask first).

### ME-02 No undo or redo; Delete removes a part at once

- **Severity:** high
- **Where:** `model_editor_dialog.py:471` (`delete_part`), the whole
  dialog (no `QUndoStack`, no `QShortcut`, no `QAction`).
- **Confirmed:** reproduced (`probes/probe2.py`, screenshot
  `07_bus_deleted_no_undo.png`): Delete on "bus" removed it with no
  dialog; mass 300 kg to 68 kg; Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y did
  nothing; the editor has zero shortcuts.
- **Task:** edit a model over many steps; try a change and go back.
- **Likely error:** delete the wrong part (selection is easy to lose,
  see ME-05), or make an edit you cannot remember how to reverse.
- **Consequence:** the only way back is Cancel, which throws away every
  other edit since the window opened. Engineers stop experimenting.
- **Fix:** an undo stack of model snapshots (the model is a small
  dataclass; deep-copy per committed edit, typing coalesced), Ctrl+Z /
  Ctrl+Shift+Z / Ctrl+Y, Delete key, a "Deleted bus. Undo" toast, and
  shortcuts for Add (Ctrl+N), Duplicate (Ctrl+D), Fit (F), shown in
  tooltips (design rule 5).

### ME-03 Part form fields vanish while the Equipment tab is open

- **Severity:** high (looks broken; the form cannot be used)
- **Where:** `model_editor_dialog.py:304` (`finish_form(self)` on the
  whole dialog) and `gui/widgets.py:837` (`FormGrid`: one label column
  for every form under the root).
- **Confirmed:** reproduced (screenshot
  `06_equipment_tab_part_fields_vanish.png`, `probe2_report.json` A):
  with the Equipment tab shown, the part form needs 813 px in a 480 px
  area; its fields move off to the right and a horizontal scroll bar
  appears. Back on another tab, the form is normal. Cause by code
  reading: `FormGrid` lines up the part form's labels with the Equipment
  form's much wider label column.
- **Task:** mount equipment on a part and adjust the part.
- **Likely error:** the user thinks the part has no values, or edits in
  the wrong place.
- **Consequence:** confusion and lost time; no data change.
- **Fix:** give the part form and each bottom tab their own form grid
  (call `finish_form` per area, not on the dialog).

### ME-04 After the first part, the form loses units and alignment

- **Severity:** medium
- **Where:** `model_editor_dialog.py:672` (`_show_part_form` rebuilds
  the form) versus `:304` (`finish_form` runs once, in `__init__`).
- **Confirmed:** reproduced (compare `03_editor_full_1920_bus_selected.png`
  and `04_second_part_form_rules_lost.png`): the first part shows
  "1.200 m", right-aligned; every later part shows "0.000" left-aligned
  with "[m]" moved to the label. Design rule 4 (units in fields,
  numbers right-aligned).
- **Task:** read and compare values across parts.
- **Likely error:** misread a value or its unit when comparing parts.
- **Consequence:** small; looks unfinished to CAD users.
- **Fix:** run `finish_form` on each rebuilt form, or build the form once
  and refill it.

### ME-05 No picking or direct manipulation in the 3D view

- **Severity:** high
- **Where:** `gui/model_view_widget.py:218-245` (the page binds no
  Plotly click event; the widget has no selection signal).
- **Confirmed:** code reading; observed in every screenshot (no part
  names, no handles).
- **Task:** find and edit the part you see ("that bracket").
- **Likely error:** pick the wrong row in the list of similar names
  (`panel +y`, `panel -y`); stock models will have 20 to 40 parts.
- **Consequence:** edits and deletes land on the wrong part (worse
  without undo, ME-02).
- **Fix:** click a part to select it (Plotly `plotly_click` through a
  `QWebChannel`), hover names, double-click to fit; later, move and
  rotate handles.

### ME-06 Placement only by centre point and 3-2-1 Euler angles

- **Severity:** high
- **Where:** `model_editor_dialog.py:716-722`, `schema/model.py`
  (`position_b_m`, `rotation_deg`); evidence in
  `model3d/stock.py` (branch `claude/project-thread-dajdjd`,
  `_PANEL_ROTATIONS`: 12 Euler triples to turn a panel onto a face).
- **Confirmed:** code reading; in template 28 the panel at y = 1.7 m
  must be worked out by hand from the bus apothem (0.6 m), the panel
  half-length (1.0 m) and the gap.
- **Task:** put a part against another part's face, at an offset, facing
  a given way.
- **Likely error:** wrong sign or order of Euler angles (yaw, then
  pitch, then roll), or a centre computed from the wrong half-size.
- **Consequence:** a panel faces the wrong way or overlaps the bus. Its
  facet normals point the wrong way, so drag and SRP torques are wrong,
  with no warning (overlap and inward facets are not checked).
- **Fix:** placement helpers that write the same two fields: "place
  against" (target part and face, own face, offset, in-plane alignment),
  rotate +/-90 deg about x, y or z, orientation by "this local axis
  points along this body direction", mirror-duplicate across a body
  plane, and a facet-normal overlay to check the result.

### ME-07 Unlabelled x, y, z boxes

- **Severity:** medium
- **Where:** `model_editor_dialog.py:852` (`_vector_row`): three
  boxes with one row label; x/y/z and roll/pitch/yaw are only in a
  tooltip.
- **Confirmed:** screenshots 03 and 04.
- **Task:** type a position or rotation.
- **Likely error:** type y into x, or pitch into roll.
- **Consequence:** a misplaced part; changes the CoM and facets.
- **Fix:** small x/y/z (roll/pitch/yaw) captions or prefixes in each box.

### ME-08 The 3D view is a preview, not a workspace

- **Severity:** medium
- **Where:** `gui/model_view_widget.py`; `model_editor_dialog.py:266-288`
  (splitter sizes).
- **Confirmed:** screenshots 02, 03, 05. At the default 1280x736 the
  view is about 545x430 px (about a quarter of the window). No standard
  views (front, top, iso), no orthographic switch, no fit to selection,
  no section or clipping, no wireframe, no grid, no part labels. When a
  hidden part is selected, nothing shows it and every other part fades
  (screenshot 05).
- **Task:** check alignment and clearances.
- **Likely error:** judge an offset or overlap wrongly in a perspective
  view without references.
- **Consequence:** geometry errors go unnoticed until results look odd.
- **Fix:** view toolbar (six standard views + iso, ortho/persp, fit,
  wireframe, labels), outline of a hidden selected part, a larger
  default share for the view, an option to collapse the bottom tabs.

### ME-09 Imported mesh parts get 0 kg, and the warning stops once any part has mass

- **Severity:** medium
- **Where:** `model_editor_dialog.py:523` (`import_obj`, `mass_kg=0.0`),
  `model3d/model.py:254` (warning only when the total is zero).
- **Confirmed:** reproduced (screenshot `08_obj_import_zero_mass.png`):
  both groups come in at 0.000 kg; the only note is "no part has a mass
  that counts toward the spacecraft's mass", which disappears once any
  other part has mass.
- **Task:** bring a CAD export into an existing model.
- **Likely error:** forget to give some groups a mass.
- **Consequence:** mass and inertia too low, silently.
- **Fix:** warn for every counted part with 0 kg; offer mass from
  material density x volume (the volume is already computed exactly) or
  "spread this total over the groups by volume".

### ME-10 Import and recompute freeze the window

- **Severity:** medium
- **Where:** `model_editor_dialog.py:523` (`import_obj`), `:1158`
  (`recompute_now`, `derive` on the GUI thread).
- **Confirmed:** reproduced (`probe2_report.json` D): a 389k-triangle,
  14 MB `.obj` froze the editor 1.5 s for the import and 3.3 s for the
  first recompute; each later mass edit took 0.31 s. Design rule 6 is
  50 ms.
- **Task:** import a detailed CAD export, then edit it.
- **Likely error:** click again while frozen; assume a crash.
- **Consequence:** frustration; double imports.
- **Fix:** read and derive in a worker with progress and cancel; cache
  derived parts by their inputs so one edit re-derives one part.

### ME-11 Flat list: no groups, multi-select, search or bulk edit

- **Severity:** medium
- **Where:** `model_editor_dialog.py:392` (`QListWidget`, single
  selection); schema has no hierarchy.
- **Confirmed:** code reading, screenshots.
- **Task:** change a set of parts together (both wings, all MLI
  surfaces), or find one part among many.
- **Likely error:** change one panel and forget its twin.
- **Consequence:** asymmetric mass and facets; a small, plausible CoM
  shift that is hard to spot.
- **Fix:** tree with groups (assemblies), multi-select with common
  fields editable, filter box, drag to reorder.

### ME-12 What drives the run is in the last tab

- **Severity:** medium
- **Where:** `model_editor_dialog.py:1108` (Use tab).
- **Confirmed:** screenshot `11_use_tab_apply_switches.png`: "Apply the
  mass properties" and "Apply the facets" sit in the seventh tab; the
  editor's main area never says that OK changes the run.
- **Task:** try a design variant "just to see".
- **Likely error:** believe the model is visual only.
- **Consequence:** OK changes the next run's mass, inertia and facets
  without the user meaning to.
- **Fix:** a header strip with the totals (mass, CoM, facet count), what
  OK will change ("OK applies: mass, CoM, inertia, 36 facets"), and the
  two switches.

### ME-13 Mass report too thin for a mass properties review

- **Severity:** medium
- **Where:** `model_editor_dialog.py:1227` (`MassSummary`).
- **Confirmed:** screenshot `12_mass_properties_tab.png`, code reading.
  Total mass, CoM, inertia about the CoM and principal axes only. No
  per-part table (mass, CoM, share), no inertia about B or a chosen
  point, no volume or area, no export.
- **Task:** hand a mass properties report to the systems engineer or
  compare with the CAD tool's numbers.
- **Likely error:** compare inertia about different points.
- **Consequence:** false discrepancies or missed ones.
- **Fix:** per-part table (sortable, copyable), reference point choice
  (CoM, B, custom), volume and area, export to CSV/JSON in the same
  schema `mass_import` reads.

### ME-14 Empty-state and small polish

- **Severity:** low
- **Where:** `model_editor_dialog.py:392-424`, `model_view_widget.py`.
- **Confirmed:** screenshot `10_empty_editor.png`: Duplicate and Delete
  enabled with no part; axis labels clipped ("_B", "y_"); new parts
  arrive with large default masses (prism 80 kg), which change the
  total at once.
- **Task:** start a model.
- **Likely error:** add a placeholder shape for looks and forget its
  default mass.
- **Consequence:** small mass error.
- **Fix:** disable actions without a selection; keep axis labels in the
  scene; start new parts at 0 kg with a "needs a mass" marker, or ask.

## 3. Gap analysis

Sources: STK glTF and articulation docs, Thermal Desktop product sheet,
FreeCAD Measure and Mass Properties docs, Onshape Mass Properties docs
(see Sources). "Need" is for mechanical engineers using SMS for mission
analysis, not as a CAD tool.

| Capability | CAD tools (FreeCAD, Onshape, SolidWorks) | Spacecraft tools (STK, Thermal Desktop) | SMS today | Gap | Need |
|---|---|---|---|---|---|
| Geometry import | Native STEP, IGES, Parasolid | STK: glTF 2.0 `.gltf`/`.glb` (COLLADA older). TD: STEP, NX, SolidWorks, Creo, ACIS | `.obj` (+ `.mtl` colour), IDM-CIC | STEP, STL, glTF | High |
| Geometry export | Everything | STK reads glTF with articulations, attach points and solar panel groups (`AGI_articulations`, `.gmdf`) | `.obj` only | glTF with STK metadata | Medium |
| Assemblies and hierarchy | Assemblies, sub-assemblies, instances | TD model browser, layers | Flat list | Groups with transforms, instances | High |
| Precise placement | Mates, mate connectors, constraints, placement by axis-angle | TD snap-on building on CAD | Centre + 3-2-1 Euler | Place-against, align, mirror, rotate steps | High |
| Direct manipulation | Pick, drag handles | Pick, drag | None | Picking first; handles later | High |
| Measuring | FreeCAD Measure: length, radius, CoM, distance (dx, dy, dz) by picking | Basic | None | Distance, clearance, bounding box | Medium |
| Mass properties report | FreeCAD Std MassProperties: volume, mass, density, area, CoG, inertia matrix, principal moments, custom reference axis/frame. Onshape: mass, volume, area, CoM, inertia about CoG, overrides, mate connector reference | TD: thermal mass | Mass, CoM, inertia about CoM, principal axes; typed/imported override; budget with margins | Per-part table, reference point, volume/area, export | High |
| Material drives mass | Density x volume | TD: material database | Library has density but mass is typed | Mass from material | Medium |
| Optical properties | Appearance only | TD: optical property per surface side; STK: solar panel groups | Cd/specular/diffuse per part; per face for primitives only; not for meshes | Per-face for meshes, two-sided, BOL/EOL (shared with thermal) | Medium |
| Deployables and articulation | Joints in assemblies | STK: articulations (rotate/translate stages, limits, pointing); TD: articulating geometry | One stowed pose per part; arrays are separate hinged effectors, not tied to parts | Joints with axis, limits, angle; link to arrays and pointing | Medium |
| Undo / redo | Yes | Yes | None in the editor | Undo stack | High |
| Views | Standard views, ortho, section, wireframe, isolate | Same | Orbit and zoom | View toolbar | Medium |
| Units | Document units, expressions ("12 mm") | Configurable | Metres only; typed units dropped | Unit-aware entry, mm display | High |
| Attach points, sensors | n/a | STK attach points | Mounted equipment with FoV cones and exclusions | (a strength) | n/a |
| Analysis from geometry | n/a | TD: radiation, conduction | Facets for drag/SRP, launcher fit, blinding, shading, exposure, thermal nodes | (a strength) | n/a |
| Parametric history, sketches | Core feature | TD: limited | None | Do not build: import from CAD instead | Non-goal |

**Position:** SMS should not become a CAD tool. It should take CAD
geometry in faithfully (STEP, STL, glTF, with units and the assembly
tree), make spacecraft-specific placement and articulation easy, and
report mass properties the way a mechanical engineer checks them. That
is where STK and Thermal Desktop also sit.

## 4. Roadmap

Effort: S about a day of one thread, M two to four days, L a week or
more. "Format" means a scenario schema step and migration (hard rule).
"Results" means a template's golden results can change. Slices that
touch `model_editor_dialog.py` cannot run in parallel (project rule: no
file overlap) and should start after the stock models PR merges.

### Wave 1: make the editor safe and usable (recommended first)

| Slice | What | Effort | Depends on | Files | Format | Results |
|---|---|---|---|---|---|---|
| **S1** | Form fixes: ME-03 (form grid per area), ME-04 (form rules on every part), ME-07 (x/y/z captions), ME-14 (empty state, axis labels) | S | stock models PR merged | `model_editor_dialog.py` | No | No |
| **S2** | Undo/redo (snapshot stack, coalesced typing), Delete key with undo toast, shortcuts (ME-02) | M | S1 (same file; can be one PR with S1) | `model_editor_dialog.py`, new `gui/model_undo.py` | No | No |
| **S3** | Unit-aware number entry: `mm`, `cm`, `in`, `deg`, `rad`, `g` converted; unknown unit shown as an error (ME-01); optional mm display for editor lengths | M | none (parallel with S1+S2) | `gui/widgets.py`, `gui/units.py`, tests | No (setting in QSettings) | No. Public behaviour of every number field changes: needs Burki's yes |
| **S4** | 3D view: click to select, hover names, standard views + iso, ortho/persp, fit, wireframe, facet-normal overlay (ME-05, ME-08) | M | S1+S2 merged (small hook in the dialog) | `model_view_widget.py`, small `model_editor_dialog.py` hook | No | No |

### Wave 2: place and check like an engineer

| Slice | What | Effort | Depends on | Files | Format | Results |
|---|---|---|---|---|---|---|
| S5 | Placement helpers: place against a face with offset and alignment, rotate +/-90 deg steps, orient by axes, mirror-duplicate (ME-06) | M-L | S4 | new `model3d/placement.py`, dialog | No (writes position/rotation) | Only through user edits |
| S6 | Measure and check: distance and clearance between parts, bounding box, overlap and inward-facet warnings | M | S4 | new `model3d/measure.py`, dialog, view | No | No (warnings only) |
| S7 | Mass report: per-part table, inertia about CoM/B/custom point, volume and area, export CSV/JSON (round-trips with `mass_import`); mass from material density; zero-mass warning per part (ME-09, ME-13) | M | S1 | `model3d/mass_properties.py`, `model_editor_dialog.py`, `mass_import.py` | New export file: decisions entry; no schema step | No (new warnings only) |
| S8 | Performance: import and derive in a worker, per-part derive cache (ME-10) | M | S2 | `model_editor_dialog.py`, `model3d/model.py` (cache) | No | No (bit-identical check) |
| S9 | Header strip: totals, what OK applies, the two apply switches (ME-12) | S | S1 | `model_editor_dialog.py` | No | No |

### Wave 3: formats and structure

| Slice | What | Effort | Depends on | Files | Format | Results |
|---|---|---|---|---|---|---|
| S10 | STL and glTF/GLB import (glTF node tree to parts, units from the file, Y-up per spec), glTF export | M-L | S8 | `model3d/` new readers, import dialog | Yes if a `format` field is added to meshes; avoidable by reading the extension | No |
| S11 | STEP import: tessellate, keep assembly tree, names and colours, units from the file | L | S10, a dependency decision | new `model3d/step_io.py`, optional extra | As S10 | No |
| S12 | Groups/assemblies: `groups` with their own placement, parts in a group, tree view, multi-select and bulk edit (ME-11) | L | S2, S5 | schema, `model3d/model.py`, dialog | Yes (optional fields, migration) | No for existing files (bit-identical when no groups) |

Dependency for S11 (needs Burki's decision): `cadquery-ocp`
(Apache-2.0 bindings; OCCT itself is LGPL-2.1 with an exception, to be
confirmed; 48-68 MB wheels; CPython 3.11-3.14) or `cascadio` (MIT,
STEP to GLB; its PyPI page lists wheels up to CPython 3.13 for 0.0.14,
a newer 0.1.1 exists, 3.14 to be confirmed). Either goes in an optional
extra, recorded in `docs/DECISIONS.md` and `THIRD_PARTY_ASSETS.md`.
STL and glTF can be read with our own small readers or `trimesh` (MIT).

### Wave 4: spacecraft-specific depth

| Slice | What | Effort | Depends on | Files | Format | Results |
|---|---|---|---|---|---|---|
| S13 | Articulation: joints on parts (hinge axis, limits, angle), deploy slider, stowed kept as a named state; link to `SolarArrayConfig` hinges and array pointing for the views | L | S12 | schema, `model3d/`, `engine/solar_arrays` link, dialog | Yes | Yes once facets follow joint angles (off by default) |
| S14 | Per-face optical properties for mesh faces, two-sided, BOL/EOL; one property set shared with thermal | M-L | thermal review thread | schema (`face_properties`), `model3d/surfaces.py`, thermal | Yes | Yes where users set them |
| S15 | glTF export with STK metadata (articulations, attach points from equipment mounts, solar panel groups) | M | S10, S13 | `model3d/gltf_io.py` | No | No |

Out of scope: parametric history, sketches, constraints solver, Boolean
modelling. Import from CAD instead.

## 5. Decisions needed

1. The first wave: S1+S2, S3 and S4 as above (recommended), or a subset.
2. S3 changes how every number field in the app treats a typed unit.
   Recommended: yes, convert known units and flag unknown ones.
3. STEP dependency (S11), later: OCP or cascadio, in an optional extra.
4. Articulation (S13) will change results where users enable it.
   Recommended: off by default, decided when the slice is planned.

## Sources

- STK glTF models (articulations, attach points, solar panel groups):
  https://help.agi.com/stk/Content/vo/glTFmodel.htm
- STK using models: https://help.agi.com/stk/Content/vo/models.htm
- Thermal Desktop product sheet (CAD import, articulating geometry):
  https://www.crtech.com/sites/default/files/thermaldesktop.pdf
- FreeCAD 1.0 Measure tool:
  https://blog.freecad.org/2025/01/20/tutorial-using-the-measure-tool-in-version-1-0/
- FreeCAD Std MassProperties:
  https://reqrefusion.github.io/FreeCAD-Documentation-html/wiki/Std_MassProperties.html
- Onshape Mass Properties (assemblies):
  https://cad.onshape.com/help/Content/massprops-asmb.htm
- trimesh: https://pypi.org/project/trimesh/
- cadquery-ocp: https://pypi.org/project/cadquery-ocp
- cascadio: https://pypi.org/project/cascadio/0.0.14
