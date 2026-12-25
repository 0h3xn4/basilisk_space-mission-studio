### Added

- **Propellant slosh** (scenario schema 20; 42 review I42-10). A
  spacecraft's new **Propellant slosh** table, on the **Power** page under
  the flexible arrays, adds the liquid that moves in a tank. Each mode is
  a spring-mass, from the tank's slosh frequency and damping ratio, or a
  pendulum, which follows the thrust. Basilisk's own state effectors carry
  them, so the liquid pushes back on the attitude. The run logs each
  mode's displacement or angles.
