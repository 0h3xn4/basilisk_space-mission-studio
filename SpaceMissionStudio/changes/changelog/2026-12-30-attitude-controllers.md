### Added

- **Choose the attitude controller of a spacecraft.** The new group
  **Controller** on the **Attitude** page has the standard MRP feedback, and
  the same without its integral term. Two steering laws keep the turn rate
  below a limit. Each has fields for its values, with units. A low-pass
  filter on the torque is there too. Until now, this took typing on
  **Software › Modules and modes**.
- **Controller test.** The new page **Attitude › Controller test** turns the
  spacecraft away from its target and shows how each controller brings it
  back. It gives the settling time, the overshoot, the final error, and the
  largest torque, rate and wheel speed. **Use this controller** takes the one
  that you pick. The command `controller-test` does the same.
- **Template 57:** a satellite that turns to the Sun with a steering law, at
  0.3 deg/s or less.

### Changed

- **Control gains that act on nothing are hidden.** They showed also when
  the spacecraft had another controller. They stay in the file. The scenario
  files and the results do not change.

### Fixed

- **The reference said that the installers carry no zig.** They do; the text
  of `fil size` says so now.
- **An exported script of a spacecraft with a rate servo in its chain runs
  again.** The script wrote no inertia for the servo, so its own check
  stopped it. The runs in the app were right.
