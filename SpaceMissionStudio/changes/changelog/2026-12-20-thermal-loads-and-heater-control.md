### Added

- **Dissipation profiles and heater control in the thermal model**
  (thermal review R7, decisions TL-01 to TL-07). A dissipation's power
  can follow a table of times, sunlight and eclipse, the flown plan's
  pointing mode or the ground contacts. A heater can read a thermostat
  on another node and have a backup thermostat in series. It can fail
  stuck closed or stuck open, run at a duty cycle, and use set points
  per plan mode.

  Each case also notes the heaters' orbit-average power beside the run's
  power budget. Heaters that take more than its surplus are a finding.
  A profile or a control makes the file use thermal section version 8,
  which 2.30 and earlier cannot open.
