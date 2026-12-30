### Added

- **Design your own attitude controller, without code.** The group
  **Controller** on the **Attitude** page has the new choice **Your own
  design**. Give gains for each axis, a gain matrix (from an LQR design, for
  example) or a state space. Add low-pass, notch and lead-lag filters, a
  deadband and torque limits. The form shows the margins, the settling time
  and the overshoot while you type.
- **Your design flies as compiled C.** The flight software export has the
  same C file. A check before the run names a design that is not stable.
- **Frequency response of the attitude loop.** **Attitude › Control margins**
  draws the gain and the phase about each body axis, for each controller.
  **Calculate the spread** gives the smallest margins when the inertia is
  uncertain.

### Changed

- **The scenario file moves to version 48**, for the table of your own
  controller. Older files open as before, and their results do not change.
