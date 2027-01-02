## Comparison with outside programs (2027-01-01)

- `tests/test_atmosphere_tables.py`: the US Standard Atmosphere 1976 ends at
  87.179 km of height, which is 86 km of geopotential altitude (EV-10). A new
  check has the density that the standard lists for 80 km.
- `tests/test_scene3d.py`,
  `test_the_sun_direction_at_an_equinox_and_a_solstice`: the direction is in
  J2000 now (EV-7). The test turns it to the equator of the date, in which an
  equinox is defined.
- `tests/golden/30_mars_optical_navigation.json`: recorded again with Mars's
  gravity constant of DE440 (EV-4).
- `tests/validation/test_v01_time_scales.py` to `test_v06_ccsds_oem.py`: the
  limits are the same. Each difference now also goes to the page of the
  validation.
