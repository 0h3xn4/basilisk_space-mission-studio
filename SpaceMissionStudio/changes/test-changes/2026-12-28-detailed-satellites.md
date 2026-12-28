## Detailed satellites for the templates (SM-1 to SM-6, 2026-12-28)

**New:** `tests/test_satellite_models.py` checks each model. The bus has
a plausible share of the mass, no unit is inside another, and the list
of equipment matches the parts. Nothing that needs the Earth flies far
from it. Each published size is on the page of sources. The stowed wings
do not touch the bus. It also checks what counts as a cover.

More new tests: the Customize dialog leaves out the parts of a
detailed model and says so (SM-8). The 3D model editor checks a model of
many parts in the background, and shows the same picture as before. A
third new test: the temperature map leaves out the covers (SM-9).

**Rewritten for the new models:** `tests/test_stock_models.py`.

**New expected numbers, the same checks:** the claims of the templates in
`tests/test_template_claims.py`, `tests/test_cli_control_margins.py`,
`tests/test_control_margins.py`, `tests/test_control_design.py` and
`tests/test_wheel_jitter.py`. The numbers follow the new inertia and
wings (`docs/changes.md`). In `tests/test_template_claims.py`, template
43 is compared with textbook formulas for each part now.
`tests/test_facet_shadowing.py` uses the new names of the panels.

**The simple satellites stay for the tests.** Some tests compare with
calculations by hand, such as the design checks and the thermal solver.
Others need few parts or the old part names. They now load templates 28,
32 and 33 as they were, from `tests/data/simple_satellites/`. These are
the tests of:

- the groups, the equipment list and the options of Generate;
- the pages of the design checks, the model analyses and the re-entry
  estimate, and the values that their cells explain;
- the thermal pages, the mesh of a node and the banded map;
- renaming a part with a stowed pose. The detailed satellites fold with
  joints.

**Changed checks:**

- `tests/test_budgets_mass_and_findings.py`: template 23 had a mass
  budget of kind "equipment list". Its parts hold the mass now
  (SM-2). So the test asks for the parts in every template. Their sum
  must be the dry mass of the run without the flexible arrays.
- `tests/test_albedo.py`: a cell of the albedo map can lie on the edge of
  a sensor's field of view. The rounding of the angle then decides if it
  counts. In that case the test asks for a reading between the integrals
  for a field of view 0.1° smaller and 0.1° larger. At most three samples
  may use this, and the others keep their tolerance.
- `tests/gui/test_thermal_viewer.py`: the avionics and the battery of
  template 33 are several units each now, which do not touch. A mesh
  needs parts that touch. So the test meshes the nodes of one part only.
- `tests/gui/test_thermal_mesh_tab.py`: Generate leaves a group of units
  without a mesh (SM-6). The test asks for triangles in every mesh.
- `tests/gui/test_spacecraft_editor.py` and
  `tests/gui/test_attitude_control_tools.py`: the suggested gains and the
  delay margin follow the new inertia. So do the gains in
  `tests/gui/test_gain_design.py` and `tests/gui/test_value_sheets.py`.
- `tests/gui/test_copy_as_script.py`: the test of the re-entry script
  gives the parts five materials in turn, not one for each name.
- `tests/test_facet_shadowing.py`, `tests/test_scene3d.py` and
  `tests/test_thruster_pulse_integrator.py`: the new part names, hinge
  fittings and mass.
- `tests/test_thermal_mesh.py`: the test that Generate meshes every node
  uses the simple satellite of template 32. For the detailed one, only a
  node of several parts may stay without a mesh (SM-6).
- `tests/test_thermal_studies.py`: the nodes of template 33 have a new
  order.
- `tests/test_json_refactor.py`: the first mounts of template 32 are on
  the body, so the test takes the first mount on the outer panel.
- `tests/test_series_categories.py` and
  `tests/gui/test_plot_workspace.py`: the shading of the outer solar
  arrays has two series now, one for each array. The plots call them
  "Cells shaded, +y outer array" and "Cells shaded, -y outer array".
- `tests/test_scenario_templates.py`: the equipment list of template 23
  has 17 items, because the trim masses are one.
- `tests/data/scenario_hashes.json`: the descriptions of templates 28 and
  43 are shorter.
- `tests/gui/conftest.py`: garbage is collected on the GUI thread only for
  a whole test file, not for each test (K44-17). Before, a file's shared
  window started its workers with the automatic collection on. On Windows
  such a worker ended the test process. A new test in
  `tests/gui/test_collection_on_the_gui_thread.py` checks it, and fails
  without the change.
- `tests/test_scene3d.py`: the wings of template 51 have drives now
  (SM-11). The roots of the wings are at 1.2 m, not at 0.75 m. The two-axis
  wing gives two groups of parts that turn: the wing, and the boom that
  does not tip. Without a joint, only the panel turns. The two hinge
  fittings of that test do not exist any more.
- `tests/gui/test_mission_view.py`: the page and a live run turn this boom
  as a third group of template 51.
- `tests/golden_capture.py`: on Windows, the outputs of template 33 may
  differ by 0.1 %, as those of template 34 may. Both have magnetic rods
  for which Basilisk's `svdcmp` does not converge in some steps (B213-11).
  Measured on Windows: 0.005 % of a wheel speed's scale. On Linux, a
  change of the orbit by 1e-14 of itself moves a wheel speed by 0.012 %.
  On Linux nothing changes.
- `.github/workflows/spacemissionstudio-cpp.yml`: the tests of the C++
  pages share their work between the processes until the end
  (`--dist worksteal`), as the other tests do. The job reached its time
  limit, because some tests of the spacecraft form take minutes.
