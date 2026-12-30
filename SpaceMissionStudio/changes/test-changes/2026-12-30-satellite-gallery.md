## The satellite gallery

- Added `tests/test_satellite_gallery.py`: every mission's satellite is in
  the gallery, each makes a valid new spacecraft in both modes, swaps change
  what they say, the pictures are of today's models, and four with moving
  parts fly in Basilisk.
- Added `tests/gui/test_satellite_gallery_dialog.py`: the filter, the
  versions, a new satellite in a blank scenario, the ticks, a swap and its
  Undo.
- `tests/gui/test_spacecraft_template_dialog.py` is gone with its dialog. The
  three tests of **New from template...** in
  `tests/gui/test_spacecraft_editor.py` are one of **Choose a satellite...**;
  Cancel is in the new file.
- `tests/gui/test_value_mark_views.py::test_new_from_template_records_the_preset`
  is now `test_a_satellite_of_the_gallery_is_recorded_as_a_preset`.
- `tests/data/scenario_hashes.json`: template 22, for its description.
- `tests/test_scenario_files.py`: a mesh of the app is copied at a save.
- `tests/gui/test_mission_guide.py`: the empty Spacecraft page's new words.
