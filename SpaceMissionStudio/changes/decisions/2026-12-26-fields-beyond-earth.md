## Gravity and magnetic fields beyond the Earth (GF-1 to GF-6)

- **GF-1 (the gravity fields):** the Moon has GRGM900C cut to degree 180,
  Mercury HgM008 with all of its 100 degrees, Venus MGNP180U to degree 70
  (all that GMAT's file has), and Jupiter the zonal terms J2 to J10 of
  NAIF's JUP365. The Moon and Venus come from GMAT under Apache-2.0.
  Mercury's file comes from NASA's Planetary Data System, whose data are in
  the public domain. All are bundled (rule Q-02; `docs/legal/DATA_TERMS.md`
  item 15). HgM008 is NASA's last field from MESSENGER. JPL's MESS160A
  has 160 degrees in the same archive, but JPL's data policy sets conditions.
  As before, the GM of a run is Basilisk's (D-07) and each field keeps its
  own reference radius (K-04).
- **GF-2 (the axes of the Moon's and Mercury's fields):** the gravity model
  reads the body's orientation turned by a constant rotation. SPICE's
  orientation stays for all else, so no kernel is added.
  - **The Moon:** from the mean-Earth to the principal axes of DE421
    (67.92, 78.56 and 0.30 arcsec, NAIF's `moon_080317.tf`). Measured
    against DE421's lunar orientation, one day of a polar orbit at 100 km
    with degree 60: 68 m off without the rotation, 4.2 m with it. NAIF's
    binary orientation kernel would remove the rest. It is a 12 MB
    download, and was left out for that size.
  - **Mercury:** 777.4 arcsec (0.216 deg) about the pole, from the prime
    meridian of `IAU_MERCURY` to that of HgM008's label, on 2013-04-09.
    Checked with the planet's 3:2 spin resonance: at the 17 perihelia of
    MESSENGER's orbits, DE430's Sun is 0.005 deg from HgM008's meridian
    and 0.211 deg from SPICE's. Without the rotation, one day of a polar
    orbit at 200 km moves by 332 m. The two spin rates differ by 2.9e-6
    deg a day. The rotation does not follow that: JPL's own rate differs
    from HgM008's by three times as much.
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
- **GF-6 (schema step 35):** an older app refuses a gravity degree around
  the Moon, Venus, Mercury or Jupiter, and a magnetic device around
  Mercury or Jupiter. So version 35 marks the files that it cannot read.
  The step only sets the version, as step 21 did.
