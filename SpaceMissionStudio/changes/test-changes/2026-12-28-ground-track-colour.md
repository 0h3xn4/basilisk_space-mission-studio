## A ground track's own colour (2026-12-28)

- New: `tests/gui/test_theme.py::test_a_ground_track_never_has_the_colour_of_an_orbit`
  and `tests/gui/test_ground_map.py::test_the_map_draws_the_track_in_its_own_colour_and_the_legend_shows_both`.
- `tests/gui/test_ground_map.py::test_the_ground_track_is_on_by_default_flown_solid_and_to_come_dashed`
  also checks the two colours the view reports (`trackColour`, `colour`).
  Nothing is weakened.
