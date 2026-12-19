## The Model area in the lists of every area (MWS-7, 2026-12-19)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | the rail's areas end with Thermal, Software, Settings | Model is between Software and Settings | slice M-2 adds the Model area (decision MWS-7); every area is still checked |
| `gui/test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height` | the areas seen are the ten of before | `model` is in the set | the new area has its header of the same height, as the test asks of every area |

New: `tests/gui/test_model_workspace.py`.
