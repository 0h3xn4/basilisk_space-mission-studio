## Radiation dose behind a shield (2026-12-26)

These decisions replace RAD-9, which left the dose out.

- **DOSE-1. The dose uses the method and the tables of NIST's
  SHIELDOSE-2** (NISTIR 5477, 1994), the usual tool for this estimate and
  the one in SPENVIS. NIST's works are not subject to copyright in the
  USA and may be distributed elsewhere (`docs/legal/DATA_TERMS.md` item
  14). Alternatives: a fit of our own (an approximation without a
  source), or a Monte Carlo transport code (large, and slow).
- **DOSE-2. The numbers come from the source package of SpacePy 0.8.0.**
  NIST's two data files are not online. The IRBEM library in that package
  has their numbers. `scripts/build_shielding_data.py` takes the numbers
  only, from a file with a pinned SHA-256. No code of IRBEM or NIST is in
  the app: `engine/shielding_dose.py` is written from the report.
- **DOSE-3. The known error of NIST's file is corrected.** For the ten
  materials that are not aluminium, the X-ray tables of the thick and the
  finite slab are in each other's place (NASA/TM-20230010640, 7.1.4).
- **DOSE-4. The dose in a sphere is that of the whole sphere.** NIST's
  program prints one half. A user who compares the two sees a factor of 2,
  so the model page says it.
- **DOSE-5. The nuclear reactions of the protons are left out.** NIST's
  report recommends not to rely on its own approximation. The page gives
  the size of what is left out.
- **DOSE-6. The spectrum is followed as the map has it**, in 1200 cells of
  the fluence above each energy. NIST's program needs a spectrum per MeV,
  which is a derivative that the map does not have.
- **DOSE-7. No total without the electrons.** The page, the command and
  the record then have the dose of the protons only, and the first note
  says that it is not the total. Rationale: a number with the name "total"
  would be too small by a factor of 10 or more behind a thin shield.
- **DOSE-8. The dose is a tab of Orbit › Radiation belts**, beside
  **Flux**. The two use the same run, maps and choices.
- **DOSE-9. The screen shows krad, and the record has Gy.** Lists of
  electronic parts use krad. The record keeps SI units.
- **DOSE-10. Solar particle events are not in it, and the notes say so on
  the page.** They need a model of their own (ESP or SAPPHIRE in SPENVIS).
  This is a follow-up in `BACKLOG.md`.
