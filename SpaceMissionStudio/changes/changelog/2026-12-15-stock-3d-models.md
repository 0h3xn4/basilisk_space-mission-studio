### Added

- **Every scenario shows a real spacecraft, not a box.** The 41
  templates that drew a 1 m cube now have a 3D model of their own, made
  from simple shapes to match what each one describes (arrays, antennas,
  sensors, thrusters). A new spacecraft, the spacecraft presets and the
  examples start with one too. Templates that already had a model keep
  it. The models set the mass properties, and the surface model where
  drag or SRP is on, so **the template files change and 20 templates
  give different attitude results** (inertia, control gains, lifetime
  area; `docs/changes.md`). Orbit-only templates give the same results.
