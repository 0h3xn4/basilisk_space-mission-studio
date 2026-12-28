## The C++ parts on Windows (WIN-9, 2026-12-27)

- The Windows job of the workflow "SpaceMissionStudio C++" now uses the
  Python, Qt and Basilisk that the setup program ships. Before, it took the
  usual Windows packages for the engine process and could not load a C++
  widget into the app. It now runs the tests of the plots, look, forms and
  3D views in today's window too.
- `tests/test_windows_stack.py`: the bundle takes the five libraries that
  `build_core.sh` builds, stops when one is missing or cannot be used, and
  both workflows that build a setup program give them to it.
- `packaging/gui_smoke.py` runs a second time in the Windows workflows, with
  Windows' own window system. Until now every Windows check of the window
  ran without a screen, which is not what a user gets.
- `cpp/tests/test_native_style.py` compares a second group box, with a longer
  title. A title is now drawn in the middle of its room as Qt does, not
  2 px from the left: on Windows it was 1 px off. A failure also says where
  each of the two pictures is drawn.
- `cpp/tests/test_native_scenes.py` looks for the first row of the legend.
  The place it clicked before was right for the font of the Linux runner only.
