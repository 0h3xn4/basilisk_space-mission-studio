### Added

- **The push of the Earth's albedo and infrared on the orbit.** A
  spacecraft can now feel the sunlight that the Earth reflects and the
  infrared that it emits (`earth_radiation_pressure`, schema 34; Spacecraft
  editor › Atmospheric drag / solar radiation pressure). It is off unless
  you turn it on, so saved scenarios give the same results. The fluxes
  come from Basilisk's `earthRadiationModel`. The force uses the solar
  pressure's area and coefficient, or its facets and their shadows.

  **Scenario › Environment › Force model** and **Explain** list it.

  Two new series give the fluxes and the force. In a 550 km orbit the push is about 36 % of the mean solar
  pressure, near the 38 % published for GRACE (ERP-1 to ERP-9).
