### Added

- **The trapped radiation along an orbit** (idea I42-15). **Orbit ›
  Radiation belts** shows the flux of the protons and electrons of the
  Van Allen belts along the last run: a world map with the South Atlantic
  Anomaly, a chart over time, and a table with the mean and peak flux and
  the fluence for each energy. The new commands are `radiation-belts` and
  `radiation-maps`. The maps are NASA's AP8 and AE8, read with the
  magnetic field IGRF-14. The analysis reads a finished run: no result
  and no scenario format changes. It gives flux, not dose. See
  `docs/models/trapped-radiation.md`.
- **The electrons need a download.** The licence of NASA's electron maps
  AE8 does not let the app contain them. **Get electron maps...**,
  **Settings › Reference data** or `radiation-maps --fetch` shows the
  source and the licence, asks, and gets the two files. Without them, the
  protons still work, and the page says that the electrons are missing.
