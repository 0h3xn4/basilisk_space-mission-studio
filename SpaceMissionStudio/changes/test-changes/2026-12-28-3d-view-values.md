## Orbit and attitude values in the 3D view (2026-12-28)

New (VAL-1 to VAL-5):

- `cpp/tests/test_view3d.cpp`: the elements against orbits made from known
  elements, the quaternion, the Euler angles, the orbit frames, the text of
  the sheets and their place in small views.
- `cpp/tests/test_view3d.cpp` also: a live run says when its body rate comes.
- `cpp/tests/test_native_view3d.py`: the sheets of a real run (template 07)
  against its recorded elements and MRPs, a live run, the drawing and the
  copy.
- `tests/test_scene3d.py`: frames at recorded times, the GM, the axes of
  body-equator elements against SPICE. `tests/test_live_view.py`: the GM of
  a live run.
- `tests/gui/test_mission_view.py`: the entries of **Show**, the choice of
  the spacecraft and the copied text.

Changed: `test_following_a_spacecraft_shows_it_at_true_size_with_its_axes`
switches the orbit values off first. The panel's line with the altitude and
the speed now shows only without them. No check is weakened.
