### Added

- **Ray-traced shading and radiation exchange in the thermal model, opt-in**
  (thermal review R8). Spacecraft › Thermal model › Solver › Ray-traced
  radiation has two options, both off by default. Shading lowers each
  face's direct sunlight by the part that other parts of the 3D model
  block, cast toward each Sun direction of the pass; the shading warning
  then goes away. Exchange finds the view factors between the outer faces
  by Monte Carlo ray tracing (fixed seed) and solves the grey exchange
  between them (Gebhart factors): a face radiates to space only through
  what it sees of space, and nodes whose faces see one another get a
  radiative link. Run › Thermal › Notes and the record `thermal.json`
  say which faces were shaded and each node's share of its emission that
  reaches space. Flexible arrays, albedo and planetary infrared are not
  traced. A model with an option on saves as thermal section version 4;
  without it, results are unchanged.

### Changed

- **The thermal shading finding** now says how to turn on ray-traced
  shading, and the findings `thermal.shading` and `thermal.margin` no
  longer name a tuning parameter (they name scenario fields in their
  text).
