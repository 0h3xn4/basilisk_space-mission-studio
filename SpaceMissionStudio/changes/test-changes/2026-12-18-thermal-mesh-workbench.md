## Thermal mesh workbench (MW-01 to MW-05, 2026-12-18)

| Test | Before | After | Why |
|---|---|---|---|
| `test_thermal_mesh.py::test_version_5_holds_the_mesh_and_lumped_sections_keep_their_version` | `THERMAL_VERSION == 5` | `THERMAL_VERSION >= 5` | the section version is 6 now (MW-01); the test's own checks (a mesh saves as version 5) are unchanged |
| `test_thermal_schema.py::test_each_rule_names_what_is_wrong` | version 6 is refused as newer | version 7 is refused as newer | version 6 is read now (MW-01) |
| `gui/test_field_editability.py` `NOT_IN_A_FORM` | - | the fields of `ThermalConfig.generation`, `ThermalGenerationConfig` and `ThermalGenerationPartConfig`, with their reason | new fields, set by the Generate dialog's Keep these choices, not by a form |

New: `test_thermal_mesh_workbench.py` (engine and format, 18 tests) and
`gui/test_thermal_mesh_tab.py` (the Mesh tab and the kept Generate
choices, 8 tests).
