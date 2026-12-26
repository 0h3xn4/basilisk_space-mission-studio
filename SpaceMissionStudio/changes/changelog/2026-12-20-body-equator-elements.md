### Added

- **Orbit elements on the central body's own equator** (decision EF-1,
  audit SIM-07). **Element plane** on the Orbit page can measure the
  inclination, the RAAN and the argument of periapsis from the central
  body's equator at the epoch. It is offered for every central body but
  the Earth. An inclination of 90° is then polar to the
  body. Switching the plane converts the elements, so the orbit does
  not move.

  The run's element series, Monte Carlo element spreads and
  generated constellations and formations use the same plane. The
  scenario file moves to schema version 28 (`orbit.element_frame`);
  older files open unchanged, and their results do not move.
