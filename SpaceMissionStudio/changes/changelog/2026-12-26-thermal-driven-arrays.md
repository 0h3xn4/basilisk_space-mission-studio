### Added

- **Sun-tracking arrays turn in the ray-traced thermal model** (decisions
  MA-01 to MA-04). **Thermal model › Solver › Ray-traced radiation ›
  Driven arrays** traces each array on a drive at the angle the run
  recorded at each time. The array then shades the bus and is shaded by
  it, and hides the planet from faces behind it. It also exchanges heat
  with the faces it sees, averaged over the pass. The option is off by
  default and needs **Arrays**, and it saves the thermal model as version
  12. Without it, results do not change.
