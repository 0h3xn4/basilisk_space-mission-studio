### Fixed

- **The run record names the solar flux the faceted radiation pressure
  really uses** (audit SIM-14). Basilisk 2.12.0 compiles its faceted
  model with 1368 W/m² at 1 AU, not the 1361 W/m² of its constants. The
  record said 1361 for every spacecraft; a spacecraft with facets now
  shows 1368. No run result changes. A faceted spacecraft feels a
  radiation pressure 0.5 % above 1361 W/m², as before; the constants
  page and the disturbance analysis say so.
