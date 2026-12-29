## VAL-1 to VAL-6: orbit and attitude values in the 3D view (2026-12-28)

Burki asked on 2026-12-28 for the attitude (quaternion, Euler angles) and
the orbit (altitude, velocity, elements) in the 3D view during a run.

- **VAL-1: the C++ view computes the numbers.** `cpp/view3d/craft_values.cpp`
  has pure functions of the position, the velocity and the attitude of the
  frame drawn. The panel is drawn with the picture of that frame. Nothing
  reaches into the run. A live run already sends these samples. The circular
  and equatorial limits are those of `service._fold_singular_angles`: the
  sheet and the plots agree.
- **VAL-2: one spacecraft at a time**, named in the sheet. It is the one
  followed last, or the one chosen in **Show › Values of**. Both sheets are
  on at first, because a switch that is off hides the feature.
- **VAL-3: a frame is at a recorded time.** `scene3d.build_scene` took even
  steps and interpolated between samples. A chord is inside the orbit: with
  60 steps an orbit at 7000 km, its middle is 9.6 km too low. The frames now
  snap to the nearest recorded sample. Positions and velocities go to the
  view unrounded.
- **VAL-4: frames.** The elements are in the frame of the recorded ones
  (EME2000, or the body's equator of epoch, SIM-07). The pole comes from
  `engine.body_rotation`, since SPICE belongs to the run. The attitude is
  from EME2000 at first, as in the plots, with RTN (`plot_frames.rtn_axes`)
  and LVLH as choices. The body rate is always `omega_BN_B`, relative to
  EME2000 in body axes as the results record it, and its heading says so. A run without an attitude has no values for
  it, although the view draws the spacecraft facing its body. The GM is the
  run's own. Without it, the elements
  are a dash, and never use the Earth's GM for another body.
- **VAL-5: the web page has no sheets.** It remains only for an install from
  source without the C++ libraries. Its entries are disabled and say why.
- **VAL-6: no body rate while a run goes on.** The live samples do not have
  it. To add it, `LiveProbe.UpdateState` would read it in the step that
  holds the pace, in Python, and NP-1 allows no more Python there. The
  sheet says that the rate comes once the run has finished. Two other ways
  were tried. A Basilisk message gives a view of itself, not a copy, so the
  step cannot pass it on to be read later. A Basilisk recorder cannot be
  read safely from the thread of the view, because a run releases Python's
  lock. The rate can come back when the probe moves to C++ (NP-2,
  `BACKLOG.md`).

Sources: Schaub and Junkins, *Analytical Mechanics of Space Systems*
(elements, Euler angles, quaternion); Shepperd 1978 (quaternion from a
matrix). No code was copied. No schema step, and no result changes.
