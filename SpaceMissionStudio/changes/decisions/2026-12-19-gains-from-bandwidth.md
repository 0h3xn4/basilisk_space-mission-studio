## Attitude gains from bandwidth and damping (GD-1 to GD-6, 2026-12-19)

42 review I42-02 step 2. The owner answered "yes but fully implement
please" (2026-12-19) to a helper that fills K and P without a format
change; the full version keeps the design in the file too, so schema
version 15.

- **GD-1: a spacecraft's optional `control_design` (`natural_frequency_hz`,
  `damping_ratio`, `inertia_axis`) keeps the design; `control_params` K
  and P stay what the run applies, and a file with a design must hold
  both.** Written only when set; the step 14 to 15 only sets the version.
  **Why:** the owner asked for the full version, so the file remembers
  what was typed; K and P authoritative means no existing result moves
  and a design never changes a run without new gains in the file.
- **GD-2: K = 4 I w_n² and P = 2 ζ I w_n, the exact inverse of the
  read-out (`engine.control_gains.gains_for`), to six significant
  figures.** **Why:** one loop model for both directions; six figures
  keep the files readable and the read-out within 1e-5 of the design.
- **GD-3: one moment of inertia to design on, the largest by default
  (or the mean or the smallest of the hub's diagonal).** **Why:** K and P
  are scalars; on the largest moment every axis gets at least the
  bandwidth and the damping asked for, since a smaller moment gives a
  faster and better damped axis. The mean matches how the reference
  gains are scaled.
- **GD-4: the design uses the hub's moments, as the page's read-out does,
  not the flight software's inertia with the solar arrays.** Control
  margins notes the difference for a spacecraft with arrays. **Why:** the
  form edits the hub's moments; the arrays are on another page and built
  lazily, and the design must not change when an unrelated section is
  built.
- **GD-5: on the page, K and P follow the design and the inertia while the
  design is on, and cannot be typed. A design opened with gains that no
  longer match it keeps the stored gains until Apply design or an edit of
  the design.** Turning the design on starts it from what the gains in
  force give (to four figures). **Why:** opening and saving a form must
  never change a run unasked; starting from the gains in force means
  turning the design on changes nothing by itself.
- **GD-6: gains that differ from the design by more than 1 part in 10,000
  are a plausibility warning (`attitude.design_stale`), not an error.**
  **Why:** the inertia can change elsewhere (the 3D model); refusing the
  file would block work, and the run is well defined by K and P.
