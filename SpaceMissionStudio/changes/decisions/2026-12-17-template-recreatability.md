## Template recreatability (audit TR, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| TR-1 | A template is recreatable when every value it sets can be given in a form row of the app, starting from a blank scenario. The Advanced JSON box of a device or the JSON page does not count, and neither does a value that the app derives (a 3D model's mass properties and facets) or writes as a record (imports, presets, value marks) | The owner, 2026-12-17: a template the user cannot make again "makes no sense". The JSON routes need the user to know the key names |
| TR-2 | `tests/gui/test_template_recreatability.py` opens each template's devices and attitude parameters in their forms and fails when a key is left to the JSON box | `test_field_editability.py` proves a free-key field (`params`) with any one key, so a missing row for another key passed |
| TR-3 | Help › Template files opens the folder above `templates/` (it holds `templates/` and `meshes/`), like Help › PDF documents opens its folder; the 3D model editor's Import dialog keeps its start folder | The template's mesh lives in the installed package, which a user cannot guess. The static file dialog stays, so the tests that answer it stay as they are |
