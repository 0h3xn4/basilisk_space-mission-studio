### Added

- **Firmware in the loop: fly the scenario with your wheel firmware**
  (slice FIL-19, case RW-12). A closed-loop case runs your firmware on
  the spacecraft's own wheels while the scenario flies. Each wheel runs
  its own build in its own process. The case compares the pointing error
  at the end with the scenario's own run, and checks the wheel speeds
  against their limit. `fil test` and **Run Tests** build the firmware
  for each wheel first. The scenario itself does not change.
- **`sil --wheel-firmware PROJECT`: your attitude flight software and
  your wheel firmware in one run** (slice FIL-19). The app builds the
  project for each wheel. Your program steps at the scenario's step, and
  each wheel at its firmware's rate.
