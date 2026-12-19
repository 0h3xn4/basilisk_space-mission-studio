## The Model area in the lists of every area (MWS-7, 2026-12-19)

| Test | Before | After | Why |
|---|---|---|---|
| `gui/test_workspace.py::test_the_areas_and_what_they_hold` | the rail's areas without Model | Model is between Budgets and Thermal, its place in the workspace kit's rail table | slice M-2 adds the Model area (decision MWS-7); every area is still checked |
| `gui/test_primary_action.py::test_every_area_shows_its_title_in_a_header_of_one_height` | the areas seen are the ten of before, and each header says the area's rail label | `model` is in the set, and each header says the area's name (`Area.name`: its title when it has one, else its label) | the new area has its header of the same height, as the test asks of every area; its header says "Spacecraft model" and its rail button "Model" (slice W0-2's `title`), so the test reaches the header text through the name |

New: `tests/gui/test_model_workspace.py`.
