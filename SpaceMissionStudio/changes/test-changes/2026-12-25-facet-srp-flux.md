## The faceted radiation pressure's own solar flux (SIM-14, 2026-12-25)

- New `tests/test_srp_flux.py` (4 tests): a black 1 m² plate at 1 AU
  feels 1368 W/m² over c in the faceted SRP; a cannonball of 1 m² with
  a reflection coefficient of 1 feels 1361 W/m²; a 1 m² panel of
  efficiency 1 makes 1361 W; the run record names the flux of each
  model (templates 26 and 03). Two of them fail on the old code.
- `tests/test_build_journal.py`: template 26's flux must be 1368 W/m²,
  not only above 1300.
