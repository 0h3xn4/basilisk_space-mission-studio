## Trapped radiation belts (idea I42-15, 2026-12-25)

- **RAD-1. The belts are an analysis of a finished run, on Orbit ›
  Radiation belts.** It reads the recorded positions
  (`analyses/trapped_radiation.py`). It adds no series to a run and no
  field to the scenario, so there is no schema step. Rationale: the flux
  does not act on the spacecraft, and a saved run can be read with other
  choices at any time.
- **RAD-2. AP8 comes from NASA's archive tape and is in the package.** The
  Space Physics Data Facility puts its data in the public domain (CC0;
  `docs/legal/DATA_TERMS.md` item 11). `scripts/build_radiation_data.py`
  makes the files from the tape files, checked by SHA-256. Two cards of
  AP8 MIN are misfiled on the tape, so the script sorts the cards by the
  number printed on them. The result has the same values as NASA's
  package `radbelt`.
- **RAD-3. AE8 is downloaded on request only, and never shipped.** NASA's
  public archive does not have AE8. NASA's package `radbelt` has it under
  NOSA 1.3, which does not agree with the EUPL. The app shows the source
  and the licence, asks, and takes only the two data files (an HTTP range
  of the published wheel), with pinned SHA-256. No test has the files:
  tests make a small map of their own, or skip. `ELECTRON_SOURCE` is the
  one place that names the source, so another source is easy to put in.
  Alternatives: protons only (no electrons for GEO and MEO, where they
  matter most), or the older AE4 and AE5 (replaced by AE8 in ECSS). The
  coordinator chose this option for the owner, who can change it.
- **RAD-4. Without AE8, everything works for protons and says that the
  electrons are missing**: the page, the command and the record. There
  is no substitute value.
- **RAD-5. The default magnetic field is the one the map was made with**,
  IGRF at 1960 or 1970, and not the field of the run's date. Rationale:
  the field is weaker now, so the date's field gives 3.4 times too many
  protons above 10 MeV at 500 km. The price is that the South Atlantic
  Anomaly shows where it was then. A note says so, and **The run's date**
  is a choice.
- **RAD-6. IGRF-14 is in the package under CC BY 4.0**, a new entry of the
  licence allowlist. IAGA's release on Zenodo states the licence
  (`docs/legal/DATA_TERMS.md` item 12). It permits redistribution with the
  credit, which is in `THIRD_PARTY_NOTICES`. Rationale: Basilisk's WMM
  coefficients start in 2025, and the maps need 1960 and 1970.
- **RAD-7. The default solar activity is the worst case**: AP8 MIN for
  protons, AE8 MAX for electrons. Rationale: it is the safe side for a
  design, and a run does not say in which part of the cycle the mission
  flies.
- **RAD-8. A map is read as NASA's routines TRARA1 and TRARA2 read it**,
  checked against a direct transcription of the routines. `L` comes from a
  traced field line and Hilton's fit. The worked example of `radbelt` comes
  out 10 % lower, because of the definition of `B0`. `radbelt` takes the
  least field on the traced line. The app takes `M / L^3`, as TRARA1 on
  NASA's archive tape does. With the `B0` of `radbelt` the app gives its number within
  1.2 % (`test_the_flux_of_nasas_own_example`).
- **RAD-9. Flux and fluence only, no dose.** A dose needs the shielding
  and a transport model. `limitations.md` says so.
