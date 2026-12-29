## FOV-1 to FOV-5: what the cameras see on the ground (2026-12-29)

Burki asked on 2026-12-29 for sensors that project their field of view on
the Earth, as an aid to plan pictures of places. This is the first part:
the outline and the ground covered.

- **FOV-1: a field of view is a closed loop of directions in the body
  frame** (`engine.footprint.GroundLook`), not a half-angle. A cone has 48
  points. Other shapes need no other code in the globe or in the map.
  `footprint.ground_looks` is the one place that says what looks at the
  ground.
- **FOV-2: the outline is worked out twice.** The C++ view does it from the
  samples that it has (`cpp/view3d/footprint.cpp`), so a live run calls no
  Python for it (NP-1). The 2D map does it in Python in its worker
  (`engine/footprint.py`). A test holds the two together to 10 m, and
  another holds the Python one against the sight test of
  `analyses.coverage`.
- **FOV-3: the places are those of the run.** The outline uses the recorded
  attitude and the Earth-fixed frame of the run, on the WGS-84 ellipsoid.
  The spacecraft is a point, as in `analyses.coverage`. A direction that
  misses the ground gives a point of the horizon, so an outline is always
  closed. It has the colour of the ground track.
- **FOV-4: the strip is the area that the outline swept.** Between two
  frames the spacecraft follows the cubic through both states and turns
  steadily, in steps of 3° or less over the ground. Frames more than 45°
  apart are not joined, because the run does not tell what lies between
  them. Ground covered twice is not darker: the globe marks each pixel once
  (a stencil buffer), and the map draws an opaque layer translucent. The
  globe keeps at most six pieces of 900,000 corners for each camera.
- **FOV-5: no outline without a recorded attitude.** A spacecraft without
  one is drawn facing the Earth. An outline from that would look like a
  result and be none.

The file format and the results do not change. The library `sms_view3d` has
version 3 of its interface.
