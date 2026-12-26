## Solar array drive follow-ups (2026-12-25)

- `tests/test_array_drive.py`: twelve new tests (end stops: the goal and the long way round, and a run that waits at the stop; the second axis's tip and a two-axis run that faces the Sun; the drive's power off the battery; the tip over long-run segments; the schema 26 fields, checks and compact saving; the build journal; the thermal faces with the tip) (SAD-8 to SAD-10).
- `tests/test_array_drive.py::test_the_drives_cover_the_schema_choices`: the drives are now three ("sun_tracking_two_axis" added). Nothing is loosened.
- `tests/gui/test_solar_array_drive_editor.py`: one new test (stops, two-axis drive and drive power round-trip in the table; bad stops named with the row).
- `tests/data/scenario_hashes.json`: recorded again for schema version 26 (each template's version line), and template 51 added.
- Template 51 (Sun-tracking solar arrays): `tests/test_template_claims.py::test_51_sun_tracking_arrays_do_what_the_description_says` and `tests/golden/51_sun_tracking_solar_arrays.json` are new. The template counts go from 50 to 51 in `tests/gui/test_home.py` and `tests/test_monte_carlo_statistics.py`, and the templates with a dry mass from 49 to 50 in `tests/test_schema_fields.py`.
- `tests/gui/test_field_editability.py`: template 27's page puts its arrays on drives (`_tracking_arrays`: end stops and drive power on the first, two axes on the second), so the new drive cells are values a cell can change. The page claims the same fields as before.
- `spacemissionstudio/engine/lineage.py` gains the rules of the drive series (`drive_angle`, `sun_angle`, `drive_elevation`), which `tests/test_lineage.py` asks of template 51, the first template with a drive.
