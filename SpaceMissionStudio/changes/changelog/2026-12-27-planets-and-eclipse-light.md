### Added

- **The central body looks like itself in the 3D view.** Mars, Mercury, Venus,
  the Moon and Jupiter have their maps, and Eros has its own shape. Each turns
  about its own axis as SPICE has it, and the Sun lights it from the right
  side. Before, they were plain spheres without a direction to the Sun.
- **A spacecraft goes dark in an eclipse in the 3D view**, also while the run
  goes on. The light is the illumination factor of the run's own eclipse
  model.

  Both need the C++ view, which the Linux package has. The Windows setup and
  an install from source follow. There the other bodies stay plain spheres,
  now lit from the side of the Sun.
