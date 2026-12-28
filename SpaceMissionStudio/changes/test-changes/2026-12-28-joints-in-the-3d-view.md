## Arms and booms in the 3D View (2026-12-28)

- `tests/test_scene_segments.py` (new): which parts a segment moves and
  where they go, the box of a segment without parts, the notes, the data
  for the view, and the frames and samples of a live run.
- `cpp/tests/test_view3d.cpp`: a segment goes where its pose puts it.
- `cpp/tests/test_native_view3d.py`: an arm and a boom are seen to move.
