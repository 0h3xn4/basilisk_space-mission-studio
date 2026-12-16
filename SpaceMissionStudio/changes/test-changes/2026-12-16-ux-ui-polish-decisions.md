## UX/UI review decisions (2026-12): Plots Export menu, plasma scale

- `tests/gui/test_plots_exports_epoch.py`: `save_png_button` and `save_svg_button` are menu actions now (UXP-5), so the tests call `.trigger()` instead of `.click()` (6 places).
- `tests/gui/test_stale_results_and_window_size.py`: checks that the new `export_menu_button` shows, where it checked the `export_button` it replaced.
- `tests/gui/test_ccsds_gui.py`, `test_results_widget.py`, `test_feature_access_gui.py`: the menu path in an expected Exports page entry and in docstrings reads "Results › Plots › Export... › Export all › ...".
- `tests/test_thermal_plot_style.py`: `test_the_temperature_scale_is_plotly_s_rdbu_reversed` is `test_the_temperature_scale_is_plotly_s_plasma` and compares with Plotly's "Plasma" (UXP-6).
