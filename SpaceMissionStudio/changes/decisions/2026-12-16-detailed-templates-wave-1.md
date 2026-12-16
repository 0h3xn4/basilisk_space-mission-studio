## Detailed templates, wave 1 (2026-12-16)

Burki (2026-12-16): "it would be great if all templates and examples would
be detailed, where it makes sense of course." The review
(`/mnt/project-files/reviews/templates-detail-2026-12.md` in the project
files, findings TD-01 to TD-10) sorts the templates into starters,
showcases and lessons. Burki chose on its decision card "Enrich in place,
in waves": the starters and showcases get the detail, the lessons that
teach one effect stay as they are, and the touched templates' results
change. Wave 1 is 07, 19, 22, 23, 26, the presets and the examples.

- **Decision TD-W1-1: the flight detail is one set, from the device
  catalog.** `engine.spacecraft_templates.add_flight_detail` gives a
  spacecraft the ASTRO APS star tracker (8 arcsec), the ARIETIS-NS gyro
  (1.5e-6 rad/s), an SS200 sun sensor on each face (110 deg, noise
  0.004), the MM200 magnetometer, four wheels in a pyramid (each axis
  35.26 deg above the XY plane, so each wheel reaches every body axis
  alike and any three still control all three axes) and navigation errors
  derived from those sensors: attitude step 8 arcsec bounded at 3 sigma,
  rate step 1.5e-6 rad/s bounded at 3 sigma, Sun heading bounded at
  0.9 deg (3 x the SS200's 0.3 deg), position and velocity those of
  template 41 (a GNSS receiver's 10 m and 0.1 m/s). Only datasheet
  values: the wheels get no friction, because the VRW-D-6 datasheet gives
  none. The presets apply it by default; `build(detailed=False)` gives the
  bus as before, which templates 27, 33, 34, 35 and 36 keep until their
  wave (their files and results do not change).
- **Decision TD-W1-2: degree-80 gravity where solar pressure is on.**
  Explain flagged 20 templates: "gravity degree 10 leaves out ~3e-05
  m/s^2, more than SRP ... degree 76 matches it". Wave 1 sets 80 in 07,
  22, 23 and 26. Measured cost on 4 CPUs: template 22 (one day, orbit
  only) 3.2 s as before; 23 5.4 s against 4.3 s; 26 +45 %. 19 has no SRP
  and keeps degree 10.
- **Decision TD-W1-3: 26 keeps Berlin as its only station.** A Svalbard
  station would downlink all the data, and the memory that overflows
  between Berlin's pass groups is the template's lesson. Svalbard stays
  in its "Try changing".
- **Decision TD-W1-4: albedo on where the sun sensors are detailed** (07,
  23, 26). The SS200 on -X reads up to a quarter of a full reading from
  Earth's reflected light alone (23). The sensors do not drive the
  control (the flight software reads the navigation message), so albedo
  changes the sensor outputs only.
- **Decision TD-W1-5: the bus loads follow template 23's equipment list.**
  07 and 19 (body-mounted cells, no payload) carry 35 W, the list's
  platform load without payload and radio, and a 150 Wh battery: 07 uses
  about 20 Wh in each 35 min eclipse, a 14 % depth of discharge. 20 keeps
  its 0 W bus: its subject is its temperatures, and its wave is with the
  thermal templates.

Basilisk's `mtbMomentumManagement` prints "no convergence in 30 svdcmp
iterations" once in a run of 23 now, as template 33 already did four
times before this change: its SVD of the field-rod matrix gets an
ill-conditioned field at one step. The dipole commands stay finite.
