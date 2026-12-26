## Solar arrays turning in the 3D view (2026-12-25)

- `tests/test_scene3d.py`: three new tests (the parts and angles of each driven array of template 51; the turned corners about the hinge with the bus left in place; the notes for an array with no joint and an angle not recorded) (SAD-11).
- `tests/gui/test_mission_view.py`: one new test (the page turns template 51's wings to the frame's recorded drive angle and tip, as `engine.scene3d.turned_vertices` does).
- `tests/data/scenario_hashes.json`: template 51 recorded again (its model's two joints, a description line, and the preset's Sun-safe `sHatBdyCmd` left out of its `fsw_params`: `hillPoint` does not use it, and `tests/gui/test_template_recreatability.py` found it left to the JSON box; the run and golden file do not change).
