## The model editor's 3D view tested on both views (CPP-10, 2026-12-27)

The tests of the model editor's 3D view click and turn through
`tests/gui/model_view.py`. On the web page they send Plotly's own events, as
before. On the C++ widget they use the mouse:

- `test_the_view_bar_sets_the_camera_and_fit_keeps_the_turned_direction`
  compares the direction after **Fit** with the one the user turned to. It no
  longer has one fixed camera.
- `test_a_click_on_a_part_names_the_part` clicks beside the model on the C++
  widget, where the page's test clicks an axis.
- `test_the_3d_view_draws_the_elements_follows_the_spacecraft_and_reads_out`
  in `test_thermal_viewer.py` reads the state through `run_view.py`.

Nothing that was checked before is left out.
