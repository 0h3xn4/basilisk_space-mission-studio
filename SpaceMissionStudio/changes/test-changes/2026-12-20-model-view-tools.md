## 3D view tools and new part masses (S4-9 to S4-15, 2026-12-20)

- `tests/gui/test_model_editor.py::test_adding_shapes_builds_the_model_and_the_view` and `tests/gui/test_readable_values.py::test_the_3d_model_editor_shows_mass_properties_as_tables`: new parts now start at 0 kg (decision S4-9), so both tests give the prism 80 kg and the panel 6 kg, the old default masses, before they read the same 86 kg total and inertia. What they check is unchanged.
- New `tests/gui/test_model_editor.py::test_a_new_part_starts_without_mass_and_says_so` and `tests/gui/test_model_view_tools.py` (section, grid spacing, labels, handles, Larger view, a click on a handle in the page).
