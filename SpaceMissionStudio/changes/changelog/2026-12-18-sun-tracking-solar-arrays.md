### Added

- **Sun-tracking solar arrays.** A flexible solar array can sit on a
  drive (**Drive** in the solar array table): **Sun tracking** turns it
  about the direction it extends toward, so that its cell side faces the
  Sun as well as one axis allows, never faster than its **Drive max
  rate** (0.5 deg/s by default), and it still bends on its hinge. A
  **fixed** drive with an initial angle holds the array turned. The run
  records each array's drive angle and, when it tracks, its angle to
  the Sun; the power and the thermal model's array faces follow the
  turned panel. The scenario file moves to schema version 11; files
  without a drive save as before apart from their version line, and
  every older file opens (idea I42-05 of the review of NASA's 42).
