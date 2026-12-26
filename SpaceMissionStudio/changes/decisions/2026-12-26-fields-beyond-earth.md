## Gravity and magnetic fields beyond the Earth (GF-1 to GF-5)

- **GF-1 (the gravity fields):** the Moon has GRGM900C cut to degree 180,
  Venus MGNP180U to degree 70 (all that GMAT's file has), Jupiter the
  zonal terms J2 to J10 of NAIF's JUP365, and Mercury the seven terms that
  Table 3 of Verma and Margot 2016 prints. The Moon and Venus come from
  GMAT under Apache-2.0 and are bundled (rule Q-02;
  `docs/legal/DATA_TERMS.md` item 14). A Mercury field that is complete to
  degree 2 and zonal to degree 6 was preferred to J2 alone: J3 and J4 are
  a quarter and a third of J2 there, and J3 moves the pericentre of an
  eccentric orbit. The full Mercury field stays open until its data page
  and its terms can be read. As before, the GM of a run is Basilisk's
  (D-07) and each field keeps its own reference radius (K-04).
- **GF-2 (the Moon's axes):** the gravity model reads the Moon's
  orientation turned by the constant rotation from the mean-Earth to the
  principal axes of DE421 (67.92, 78.56 and 0.30 arcsec, NAIF's
  `moon_080317.tf`). SPICE's IAU_MOON stays for all else, so no kernel is
  added. Measured against DE421's lunar orientation, one day of a polar
  orbit at 100 km with degree 60: 68 m off without the rotation, 4.2 m
  with it. NAIF's binary orientation kernel would remove the rest. It is a
  12 MB download, and was left out for that size.
- **GF-3 (the magnetic fields):** Mercury and Jupiter use Basilisk's
  `magneticFieldCenteredDipole`. Mercury has Basilisk's own values.
  Jupiter has the dipole of JRM33, set through the module's public fields,
  because Basilisk's helper gives Jupiter the Earth's polarity. No field
  model was written, so the Moon, Venus, Mars and the Sun stay refused.
- **GF-4 (who reads the field):** all four users of the Earth's field are
  open around Mercury and Jupiter: the magnetometer, magnetic momentum
  management, the residual dipole and momentum-bias torque rods. None of
  them assumes the Earth: each reads the field message only.
- **GF-5 (J2 of the generators):** the Walker and formation generators
  use the J2 of the field that the run flies. For the four new bodies
  that is the file's J2. Basilisk's `J2_MERCURY`, 60e-6, is 19 % above
  the measured value.
