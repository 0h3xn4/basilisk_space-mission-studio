### Added

- **The radiation dose behind an aluminium shield** (DOSE-1 to DOSE-10).
  **Orbit › Radiation belts** has a new tab, **Dose**. It shows the dose
  of the trapped protons and electrons, and of the X-rays that the
  electrons make, for each thickness from 0.05 to 100 mm. You choose the
  material that takes up the dose, the shape of the shield and the length
  of the mission. The new command is `radiation-dose`. The tables are
  those of NIST's SHIELDOSE-2, and the result agrees with NIST's program.
  Solar particles and cosmic rays are not in the dose. Without the
  electron maps, the app gives the dose of the protons and no total. No
  result of a run and no scenario format changes. See
  `docs/models/radiation-dose.md`.
