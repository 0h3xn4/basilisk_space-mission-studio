## The faceted radiation pressure's own solar flux (SIM-14, 2026-12-25)

- **SIM-14 (finding, low): the faceted SRP pushes with 1368 W/m², and
  the run record said 1361.** Measured: a black 1 m² plate facing the
  Sun at 1 AU in bsk 2.12.0's facetSRPDynamicEffector feels
  4.5632e-6 N, which is 1368 W/m² over c. The cannonball
  radiationPressure and simpleSolarPanel give 1361, the value of
  astroConstants and of `constants.SOLAR_FLUX_1AU_W_M2`. The Basilisk
  source in this repository reads 1361 for both models, so the installed
  binary differs from it. Where 1361 is used: the cannonball SRP, the
  solar panels, the thermal environment and albedo, operations
  resources, shading, and the disturbance analysis' worst SRP torque.
  The constants page already named 1368 for the faceted SRP.
- **Built:** the run record gives a faceted spacecraft 1368 W/m² and
  says where it comes from (`environment_models.BASILISK_FACET_SRP_FLUX_W_M2`).
  `tests/test_srp_flux.py` measures all three models.
- **Not changed: any run result.** Scaling the facet areas of the SRP
  by 1361/1368 would make a faceted run push with 1361 W/m². Measured:
  template 21 moves 1 cm in a day, template 26 9 cm in two days. Every
  faceted golden file would change.
  That choice is the coordinator's and Burki's; until then the run
  keeps Basilisk's own value.
