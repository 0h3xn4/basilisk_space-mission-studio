## Thermal model generation dialog (TG-01, 2026-12-17)

New: `tests/test_thermal_generate_options.py` (the generator's choices:
no choice, a part left out, parts sharing a node, a part's mesh,
material and coating, the contact coefficient and switches) and
`tests/gui/test_thermal_generate_dialog.py` (the preview follows the
choices, Generate waits for it, a bad number names its cell, the typed
coefficient, the preview drawn within 50 ms).

Changed, only in how they reach the widget (Generate now opens a
dialog):

- `tests/gui/test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`
  and `tests/gui/test_thermal_mesh_editor.py::test_generate_always_meshes`:
  after Generate they wait for the dialog's preview and accept it. The
  first no longer patches the "Replace the thermal model?" question,
  which the dialog's text replaces. Their checks are unchanged.
- `tests/gui/test_dialogs_fit_the_screen.py`: the new dialog is in
  `_FACTORIES`.
