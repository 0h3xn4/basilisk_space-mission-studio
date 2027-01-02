## The user's own satellites in the gallery (OWN-1 to OWN-7, 2027-01-02)

- **New:** `tests/test_own_satellites.py`: each spacecraft of each bundled
  mission saved and used again, what is left out, imported 3D files, a
  full disk, damaged files, and a run in Basilisk of a new scenario with a
  saved satellite. `tests/gui/test_own_satellites_gui.py`: the window that
  saves, and the user's satellites in the gallery.
  `cpp/tests/test_native_model_view.py` has a test of the picture, which
  is drawn from the side that the user turned to.
- **Added to:** `tests/gui/test_dialogs_fit_the_screen.py` has the three
  new dialog classes.
  `tests/gui/test_feature_access_gui.py::test_the_scenario_commands_click_the_pages_buttons`
  also starts the command **Save spacecraft to the satellite gallery...**
  and expects its dialog after the four that it had.
