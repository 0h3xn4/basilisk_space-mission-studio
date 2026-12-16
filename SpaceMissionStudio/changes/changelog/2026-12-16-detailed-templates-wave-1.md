### Changed

- **Templates 07, 22, 23 and 26 and the four spacecraft presets are more detailed** (template detail review, wave 1; decisions TD-W1-1 to TD-W1-5). The presets of **New from template...** and the spacecraft of 07, 23 and 26 now carry flight hardware with the datasheet values of the device catalog: an ASTRO APS star tracker, an ARIETIS-NS gyro, an SS200 sun sensor on each of the six faces, an MM200 magnetometer and four reaction wheels in a pyramid. The flight software now sees the attitude, the rate and the Sun through the errors of those sensors. Sun-safe pointing therefore holds the Sun within about 1.2 deg. Templates 07, 22, 23 and 26 use degree-80 gravity, as Explain asked next to solar pressure (ECSS-E-ST-10-04C 4.2.1b). Templates 07, 23 and 26 add Earth's albedo on the sun sensors. Their results change; `docs/changes.md` lists the numbers.
- **Templates 07 and 19 have a real bus load** (TD-05): 35 W and a 150 Wh battery. Before, 07 had 12 W and 80 Wh, and 19 had 8 W and 40 Wh.
- **Template 23's equipment list has 16 items**: four reaction wheels (12 kg), six sun sensors, a magnetometer and a GNSS receiver; the payload allocation is 49.5 kg, so the list still adds up to 150 kg.

### Added

- **`examples/build_a_scenario.py --hardware`** builds the 150 kg microsatellite preset with all its hardware in full attitude (TD-10).
