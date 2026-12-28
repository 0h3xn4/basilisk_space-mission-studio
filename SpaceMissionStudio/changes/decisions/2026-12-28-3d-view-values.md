## OV-1 to OV-5: orbit and attitude values in the 3D view (2026-12-28)

Burki asked on 2026-12-28 for the attitude (quaternion, Euler angles) and
the orbit (altitude, velocity, elements) in the 3D view during a run.

- **OV-1: the C++ view computes the numbers.** `cpp/view3d/craft_values.cpp`
  has pure functions of the position, the velocity and the attitude of the
  frame drawn. The panel is drawn with the picture of that frame. Nothing
  reaches into the run. A live run already sends these samples. Its probe
  now also takes the body rate, from the attitude message it reads anyway. The circular and equatorial limits are those of
  `service._fold_singular_angles`: the sheet and the plots agree.
- **OV-2: one spacecraft at a time**, named in the sheet. It is the one
  followed last, or the one chosen in **Show › Values of**. Both sheets are
  on at first, because a switch that is off hides the feature.
- **OV-3: a frame is at a recorded time.** `scene3d.build_scene` took even
  steps and interpolated between samples. A chord is inside the orbit: with
  60 steps an orbit at 7000 km, its middle is 9.6 km too low. The frames now
  snap to the nearest recorded sample. Positions and velocities go to the
  view unrounded.
- **OV-4: frames.** The elements are in the frame of the recorded ones
  (EME2000, or the body's equator of epoch, SIM-07). The pole comes from
  `engine.body_rotation`, since SPICE belongs to the run. The attitude is
  from EME2000 at first, as in the plots, with RTN (`plot_frames.rtn_axes`)
  and LVLH as choices. The body rate is always `omega_BN_B`, relative to
  EME2000 in body axes as the results record it, and its heading says so. A run without an attitude has no values for
  it, although the view draws the spacecraft facing its body. The GM is the
  run's own. Without it, the elements
  are a dash, and never use the Earth's GM for another body.
- **OV-5: the web page has no sheets.** It remains only for an install from
  source without the C++ libraries. Its entries are disabled and say why.

Sources: Schaub and Junkins, *Analytical Mechanics of Space Systems*
(elements, Euler angles, quaternion); Shepperd 1978 (quaternion from a
matrix). No code was copied. No schema step, and no result changes.
