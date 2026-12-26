## Earth albedo and infrared pressure (ERP-1 to ERP-9, 2026-12-26)

The owner asked for it on 2026-12-26, for release 2.34.0. It was left
out before because Basilisk has no module that turns the flux into a
force (`docs/reference/limitations.md`, earlier text).

- **ERP-1 Basilisk's `earthRadiationModel` gives the fluxes.** It is the
  Knocke, Ries and Tapley (1988) patch model. It sums the albedo of each
  sunlit patch and the infrared of each patch that the spacecraft sees,
  each with a flux-weighted direction. **Why:** it is the module Basilisk's
  developers made for this; the app does not compute the fluxes itself.
- **ERP-2 Its defaults are kept.** The albedo is 0.3, the infrared flux
  237 W/m^2 and the grid 180 x 360 patches. The per-patch eclipse is off:
  a patch on the night side gives no albedo either way. **Why:** they
  are the values the module ships with. An albedo map stays future work.
  The grid costs about 0.7 ms per dynamics step; a coarser one would
  change the module's own resolution.
- **ERP-3 The force uses the net flux, not the summed flux.** The
  module's `albedoFlux` and `irFlux` are the plain sums of the patch
  fluxes, whose pushes partly cancel. For a uniform Lambertian sphere
  the net flux is the sum times `(1 + cos(rho)) / 2`, with
  `sin(rho) = R / r`. The force uses that factor times the module's
  flux, along the module's direction. **Why:** with the sum the push
  would be 1.4 to 1.5 times too large in a low orbit.
- **ERP-3a How exact the factor is.** It is exact for the infrared. For
  the albedo it is within 1 % with the Sun up to 60 deg from the zenith,
  where the albedo is large. `tests/test_earth_radiation_pressure.py`
  checks both against a patch sum.
- **ERP-4 A Python module writes the force.** It reads the module's
  output each step and writes an `extForceTorque` effector of its own,
  like `engine.facet_shadowing`. **Why:** the effector that Basilisk's
  documentation names, `facetERPDynamicEffector`, is not in Basilisk
  2.12, nor in its 2.14 development documentation.
- **ERP-5 It uses the solar pressure's optical properties, so it needs
  `enable_srp`.** Without facets, the force is `Cr A F / c` on
  `srp_area_m2` and `srp_coeff`. Both are read from the
  `radiationPressure` effector when the run starts, so a Monte Carlo
  draw of the coefficient applies to both pressures. With facets it uses the equations of
  `facetSRPDynamicEffector` (`facet_shadowing.radiation_force_torque`),
  with the facets' lit parts when `facet_shadowing` is on. **Why:** one
  set of surface properties for both kinds of light, as Knocke's model
  assumes.
- **ERP-6 Only around the Earth.** The schema refuses it for another
  central body. **Why:** the module's constants are the Earth's.
- **ERP-7 Off by default and written only when set.** **Why:** saved
  scenarios run as before; the field adds schema step 34.
- **ERP-8 The size was checked against published values.** Template 22
  (550 km, area to mass 0.01 m^2/kg) gives a mean of 1.34e-8 m/s^2, 36 %
  of its mean solar pressure. Vielberg and Kusche (2020, J. Geodesy 94:43)
  give about 1.4e-8 against 3.7e-8 m/s^2 (38 %) for GRACE in January
  2010. **Why:** the user asked for a check of the effect's size.
- **ERP-9 The Force model lists it as each spacecraft's choice.** The
  Environment page and Explain show a row for it around the Earth, and
  **Not modelled** names the spacecraft without it. Around the other
  planets, the Moon and the small bodies, **Not modelled** says that
  their albedo and infrared are left out. **Why:** the list of what no
  run models still named it, which was wrong once a spacecraft could
  turn it on.
