## Joints in the 3D model (ART-1 to ART-9, 2026-12-20)

- New `tests/test_model_joints.py` (placements, nesting, stowed, file format, refusals, renames) and `tests/gui/test_model_editor_joints.py` (Joints tab, solar array line, Deploy slider, undo).
- `tests/data/scenario_hashes.json`: every template's saved text and scenario hash recorded again; the only change in the templates is `schema_version` 16 to 17 (decision ART-9).
- `tests/gui/test_field_editability.py`: page `model_28` adds a joint (`_model_groups_and_joint`) and claims `SpacecraftModelConfig.joints` and `ModelJointConfig`; a joint's `groups` (Groups menu) and `solar_array` (Solar array menu) are listed in `NOT_IN_A_FORM` with the joint tests that drive them. New test `test_the_groups_menu_adds_and_takes_away_a_carried_group`.
- `tests/gui/test_field_paths.py`: `COUPLED` lets a part rename also rename `model.joints[i].parts[j]`, and a group rename `model.joints[i].groups[j]` (a joint names them, like a face or a pose).
- `tests/test_prince_dormand.py::test_a_dp87_scenario_saves_and_opens_with_its_integrator`: a saved dp87 scenario is checked against `CURRENT_SCHEMA_VERSION` (and at least 16, which dp87 needs) instead of the literal 16, as `tests/test_migrations.py` does; schema 17 is written now.
