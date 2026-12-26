## Driven solar arrays in the traced thermal scene (MA-01 to MA-04, 2026-12-26)

Backlog item for 2.33.0. A Sun-tracking array's own faces already took
their sunlight and infrared at the recorded drive angle (SAD-6). The
ray-traced scene left driven arrays out (RT-02), so they shaded nothing
and saw nothing.

- **MA-01 Opt-in, at the recorded pose.** `radiation.driven_arrays`
  (thermal section version 12, needs `arrays`) traces each driven array
  as the thin panel of RT-02. The panel turns about its deploy direction
  by the recorded drive angle. It turns about its hinge by the recorded
  deflection and a two-axis drive's tip. An angle that was
  not recorded is the initial one. **Why:** off by default, so no saved
  model changes its results (TW-01).
- **MA-02 One scene per pose.** The times are grouped by pose, the angles
  rounded to 1 deg for the Sun and 2 deg for the planet. Each pose's
  scene casts the Sun or nadir directions of its own times only.
  **Why:** a tracking array follows the Sun, so the pose changes about as
  often as the Sun direction, and the cost stays close to RT-01's.
- **MA-03 The exchange is averaged over the pass.** The view factors are
  found for each pose rounded to 30 deg and averaged by the share of the
  recorded times spent there. **Why:** the solver's radiative links are
  fixed over a pass. Time-varying links would change the solver, and
  each array's own sunlight already follows the drive.
- **MA-04 The traced panel replaces the parts drawn for it.** The 3D
  model's parts that a joint naming a traced driven array carries leave
  the scene. **Why:** they stay at their drawn angle, so they would hide
  the panel inside them and shade the bus where the array no longer is.
  A fixed array with `arrays` keeps the RT-02 scene. Its drawn parts are
  still traced, so that its results do not change.
- **MA-05 Drawn parts give way to every traced array.** With `arrays`,
  the parts drawn for a fixed array leave the scene too. A joint naming
  the array carries them, or they count toward no mass and overlap its
  panel, like template 27's wings. The coordinator chose this under
  Burki's standing permission. **Why:** the panels sat inside the drawn
  wings, at -256 deg C in template 27 with all ray tracing on. They now
  reach -72 to +90 deg C, and no shipped scenario traces arrays.
