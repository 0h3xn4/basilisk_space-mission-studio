## What the cameras see on the ground (2026-12-29)

- `tests/test_footprint.py` (new): the outline against plain geometry and
  against the sight test of `analyses.coverage`, the steps between two
  frames, and areas over the date line and around a pole.
- `tests/gui/test_ground_map.py`: the strip and the outline on the 2D map,
  a camera narrower than a pixel, and the strip painted in steps.
- `cpp/tests/test_native_view3d.py`: the outlines of the C++ view against
  `engine.footprint`, the strip forward and backward, its switch, a run
  without an attitude and a live run.
- `tests/gui/run_view.py`: the helper `with_camera`.

No test was removed or made weaker.
