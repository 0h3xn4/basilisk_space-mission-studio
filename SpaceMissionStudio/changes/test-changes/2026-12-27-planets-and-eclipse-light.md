## Central bodies and eclipse light in the 3D view (VW-13 to VW-17, 2026-12-27)

- New: `tests/test_body_rotation.py` compares the turn of each body and the
  direction to the Sun with SPICE.
- New in `tests/test_scene3d.py` and `tests/test_live_view.py`: the scene
  around Mars, and the light from the eclipse model, recorded and live.
- New in `cpp/tests/test_native_view3d.py`: each body has its own picture and
  turns, and a spacecraft gets darker in the penumbra and the umbra.

No test was removed or weakened.
