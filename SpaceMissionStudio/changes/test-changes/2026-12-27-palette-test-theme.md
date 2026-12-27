## The palette test puts the light theme back (2026-12-27)

`tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it`
runs each command, also View > Theme, and the last theme command is Dim.
It left the Dim theme for the next tests in the same worker process.
`tests/gui/test_thermal_views.py::test_a_theme_switch_redraws_the_plot_in_the_new_theme`
starts from the light theme, so it failed when it came later in that
process (Windows shard 5/5, 2026-12-27). The test now takes the fixture
`restored_theme`. No check changed.
