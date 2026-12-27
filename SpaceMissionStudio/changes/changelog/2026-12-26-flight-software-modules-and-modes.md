### Added

- **Choose the modules and pointing modes of a spacecraft's flight
  software (SW-22).** Software › Modules and modes adds modules of
  Basilisk's flight software: a rate-based steering law with its servo, a
  controller without an integral term, a torque filter, and turns of the
  reference attitude. It also adds further pointing modes, and changes
  between them on the pointing error, the rates, the wheels, the battery,
  the Sun or the time. The C export and SIL take the modules. A scenario
  without them runs as before. Scenario files now have schema version 36.

### Fixed

- **The JSON page offers the fixed choices of the firmware section.** The
  kinds of faults, buses, cases, metrics and warnings had no choices, and
  their help named them as references.
