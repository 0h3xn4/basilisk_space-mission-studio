## Libration-point orbits: L3 to L5, Lissajous orbits and the rotating-frame view (2026-12-20)

Follow-up FU-LP of the 42 review idea I42-12 (part 1: the orbits and the
view; station keeping follows). The work ran under the owner's standing
permission (2026-12-13). Schema version 24. The golden files are
byte-identical.

- **Decision LP-15: L3 offers the planar Lyapunov family only.** Its
  linear start and Howell's planar correction work as at L1 and L2. The
  L3 halo family branches off far from the point: the correction from
  Richardson's L3 series lands on halos with in-plane amplitudes near a
  third of the primaries' distance (Earth-Moon: about 115,000 km), not
  on small ones. **Why:** a family the app cannot find near the point
  would be refused for most amplitudes a user types. The amplitude limit
  at L3 is a quarter of the primaries' distance.
- **Decision LP-16: L4 and L5 offer the short-period planar family.**
  The start is the linear mode of the larger frequency (Szebehely,
  section 5.8); a Gauss-Newton correction of the periodicity with the
  state transition matrix keeps the start position and changes the
  velocity and the period (least squares: the Jacobi constant makes one
  condition redundant). The amplitude is the largest distance from the
  point, matched by a secant iteration; phase 0 is where the orbit is
  farthest from the point. The limit is 0.05 of the primaries'
  distance. **Why:** the long-period family takes about 220 years in
  the Sun-Earth system, longer than any run; the short-period orbit is
  the one a mission would fly. The Earth-Moon L4 and L5 orbits are
  periodic in the CR3BP only: the Sun's pull moves the spacecraft far
  from them in the real run, and the departure warning says so.
- **Decision LP-17: a Lissajous orbit is the linear centre-manifold
  solution, made continuous by minimum-norm multiple shooting.** Two
  amplitudes (out of plane: `libration_amplitude_km`; in plane, the
  largest |y|: the new `libration_y_amplitude_km`) and two phases
  (`libration_phase_deg`, the new `libration_z_phase_deg`). Patch points
  every quarter of the in-plane period over four revolutions; each
  iteration solves the continuity conditions for the smallest change of
  all patch states (Howell and Pernicka, 1988). The run starts at the
  first patch state. L1 and L2 only. The two new fields are written only
  for a Lissajous orbit, so every other scenario saves and hashes as
  before. **Why:** four revolutions keep the extents within about 10 %
  of the amplitudes typed and take about a second; the orbit is
  unstable anyway, so a longer corrected span would not keep a run on it
  without station keeping.
- **Decision LP-18: Results › Libration Orbit, a view of the run's own
  rotating-frame series.** A tab after the 3D View, the Sky View and
  Relative Motion, shown while the run has a spacecraft on a
  libration-point orbit. Four views (3D, x-y, x-z, y-z) in thousands of
  km; the three-body orbit dashed; the point, the nearer body (the
  Earth, the Moon; for L3 the larger body, hidden when it is more than
  20 orbit sizes away), the start and the time cursor as markers; the
  headline figures as a value sheet. **Why:** the page reads only
  `<sc>.libration.position_R`, so nothing is added to the run; it
  follows the Relative Motion page's layout and plot machinery.
- `engine.libration.rotating_offset_m` subtracts the point's y too
  (non-zero only at L4 and L5).
