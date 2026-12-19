### Added

- **Attitude gains from a bandwidth and a damping ratio** (42 review
  I42-02 step 2). The spacecraft's **Attitude control** page has
  **Gains from bandwidth and damping**: type the loop's natural
  frequency (Hz) and damping ratio, pick the moment of inertia to design
  on (largest, the default, mean or smallest), and K and P are worked out
  from the inertia (K = 4 I w_n², P = 2 ζ I w_n). Turned on, the fields
  start at what the gains in force give. K and P then follow the design
  and the inertia. The scenario keeps the design and K and P, and the run
  applies K and P, so no result changes. When the gains no longer match
  the design, the page keeps them and offers **Apply design**, the checks
  while editing warn (rule `attitude.design_stale`), and **Attitude ›
  Control margins** adds a note; that page shows the design under
  **Gains designed for**, and `control_margins.json` writes it as
  `design`.

### Changed

- **The scenario file moves to schema version 15**: a spacecraft's
  optional `control_design` (`natural_frequency_hz` [Hz],
  `damping_ratio`, `inertia_axis`), written only when set. Older files
  open unchanged (the step only sets the version); a version 15 file
  does not open in 2.30.0 or earlier. The templates change only on their
  `schema_version` line.
