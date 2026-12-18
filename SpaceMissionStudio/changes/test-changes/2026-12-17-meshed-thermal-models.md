## Meshed thermal models (TM-01 to TM-09, 2026-12-17)

New: `tests/test_thermal_mesh.py` (elements, edges, contacts, a meshed
bar against `Q dx / (k t W)`, sparse against dense, a very conductive
shell against the lumped node, couplings on elements, version 5, the
generator, face entries, exchange refused), `tests/gui/test_thermal_map.py`
(bands, legend, colours, the 3D tab, its 50 ms budget, a lumped case
face by face) and `tests/gui/test_thermal_mesh_editor.py` (the Nodes
table's mesh columns, Generate always meshed, TM-09).

Changed, because templates 33, 34 and 48 are meshed now (TM-07) and the
section has a version 5:

- `tests/test_thermal_schema.py`: the refused version is 6 (5 is read
  now).
- `tests/test_thermal_radiation.py`, `tests/test_thermal_margins.py`,
  `tests/test_thermal_case_matrix.py`: `_raw()` and the `run_33` fixture
  take template 33 as it was, lumped (meshes removed, version 1): these
  tests are about the lumped section's versions, margins, flown cases and
  ray-traced exchange (which refuses a meshed model). Their checks are
  unchanged.
- `tests/test_thermal_margins.py::test_every_template_still_saves_its_thermal_section_as_version_1`:
  the three meshed templates save as version 5; every template still
  has no margins, which is what the test is about (TW-04).
- `tests/test_thermal_studies.py`: the `prepared` fixture is lumped as
  before; the sweep test also runs on the meshed template
  (`prepared_meshed`, the same run). No check is weaker.
- `tests/gui/test_field_editability.py`: template 33's page claims the
  new `ThermalNodeConfig.mesh` and `ThermalMeshConfig`; the probe changes
  each through the Nodes table's cells.
- `tests/test_golden_outputs.py`: templates 33 and 34 join `_SLOW`
  (about 2 min each now that they are meshed); 48's note gives its new
  time. Their fingerprints are checked as before wherever slow tests run
  (CI).
- `tests/test_thermal_analysis.py`: `_scenario()` builds its lumped
  model with `thermal.generate.generate(sc)` instead of
  `api.thermal_model(scenario)`, which always meshes now (TM-09). The
  model and every check are unchanged.
