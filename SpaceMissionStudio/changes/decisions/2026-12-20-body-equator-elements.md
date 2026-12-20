## Orbit elements on the central body's equator (EF-1 to EF-5, 2026-12-20)

Audit SIM-07 found that classical elements around another body are
referred to the Earth's equator (EME2000). Burki decided "label now,
frame later" on 2026-12-12; the label is in since #436. This is the
frame, under Burki's standing permission of 2026-12-13.

- **EF-1 A per-orbit `element_frame`, "eme2000" or "body_equator"
  (schema 17).** "eme2000" is the default and what every older file
  means. It is written only when it is "body_equator", so older files
  save and hash as before. It applies to classical elements only.
  **Why:** a file format change is the only way to say what the numbers
  mean; a default that keeps the old meaning moves no result.
- **EF-2 Frame E: the body's IAU pole at the scenario epoch, x on the
  ascending node on the EME2000 equator.** The pole comes from SPICE
  (`pxform` from J2000 to `IAU_<BODY>` in `pck00010`), so the Moon and
  Jupiter get their periodic terms. E is fixed for the run.
  **Why:** "polar" should mean polar to the body as it is at the
  mission's epoch. The Moon's pole moves by degrees over its 18.6-year
  cycle, so a J2000 pole (GMAT's `BodyInertial`) would be off by that
  much in 2030. The node convention is the IAU's.
- **EF-3 The Earth offers no body-equator plane.** Validation refuses
  it. **Why:** the Earth's IAU pole at J2000 is N's z axis, so E would
  have no node and nothing to add.
- **EF-4 Everything that reads or writes those elements uses the same
  plane.** These are the run's `orbit_elements` and
  `orbit_elements_mean` series and the Orbit page's conversions. A
  Monte Carlo element spread is drawn around the typed elements in E,
  and the state is then turned into N; the drawn values a batch reports
  are E elements. A Walker constellation, a phasing formation and an ROE
  formation keep the plane of the orbit they start from. The provenance
  names frame E and maps the element series to it.
  **Why:** a spread or a pattern typed in one plane and applied in
  another would scatter the orbits the user did not mean to scatter.
- **EF-5 Switching the plane converts the elements.** The Orbit page
  keeps the orbit where it was and says so under the box. Without an
  epoch the numbers stay, and the line says that the orbit moved.
  **Why:** a plane switch is a change of how the orbit is written, not
  of the orbit. Template 31 keeps its EME2000 elements, so its golden
  results stay byte for byte the same.
