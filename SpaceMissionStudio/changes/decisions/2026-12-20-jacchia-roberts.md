## Jacchia-Roberts atmosphere (JR-1 to JR-7, 2026-12-20)

Burki asked for every idea of the 42 review ("All of them", 2026-12-18,
and 2026-12-20: no idle or future-work items). This is I42-14 of the
environment group. Users had asked for Jacchia-Roberts, and Basilisk has
none.

- **JR-1 Schema step 20.** `atmosphere_model` `jacchia_roberts` is a
  value a version 20 reader refuses, so the file version steps;
  `_migrate_20_to_21` only sets the version.
- **JR-2 GMAT's code, translated, under its own licence.** The report
  named GMAT's `JacchiaRobertsAtmosphere.cpp` (Apache-2.0) as the source,
  not 42's simplified copy (NOSA). `engine/jacchia_roberts.py` keeps
  GMAT's notice, says what changed and stays Apache-2.0. Its licence
  ships beside it (`engine/GMAT_LICENSE.txt`) and the component is in
  `THIRD_PARTY_NOTICES`.
- **JR-3 Checked against GMAT's own functions.** GMAT's density
  functions were compiled unchanged with a small driver. The port gives
  their density to 1e-12 on 36 cases from 80 to 2600 km; the cases are
  a test file.
- **JR-4 The same space weather as NRLMSISE-00.** The model reads the CSV
  that `engine.spaceweather.resolve_for` makes. It takes F10.7 of the day
  before and its 81-day mean on the day. Kp is from the 3-hour Ap 6.7
  hours earlier, by the standard Kp steps. Source, forecast percentile and the files
  apply as for NRLMSISE-00.
- **JR-5 SMS's own module, with Basilisk's atmosphere interface.** It
  takes the geodetic proxies, as Basilisk's models do, and writes
  `AtmoPropsMsg` for the drag effector. The Sun is the SPICE Sun; the
  lifetime estimate uses the Astronomical Almanac's formula.
- **JR-6 Three guards where GMAT stops or divides by zero.** Below 100 km
  GMAT refuses; SMS uses the model's 90 to 100 km branch. At an hour angle
  of exactly 180 deg GMAT throws; SMS uses that angle. At a solar
  declination of exactly 0 SMS takes the sign of +0.
- **JR-7 The other environment ideas get their own steps.** Self-shadowed
  drag and SRP (I42-16) and trapped radiation (I42-15) are larger. Each
  comes as its own change with the next free schema number.
