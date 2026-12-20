### Added

- **Device interfaces for firmware in the loop, and the reaction wheel's
  first one** (slices FIL-12 and FIL-13). A device interface is defined
  once, as data. From it the app writes the C header, a stub that
  compiles, the glue to the SIL ports, the firmware program and the
  interface ICD. The reaction-wheel interface, version 1, carries the
  configuration, the commands, the measured speed, count, current, bus
  voltage and temperature in. It carries the drive mode, the current
  or voltage set point and the status flags out. Its structs have no
  padding on 32-bit and 64-bit targets, and a firmware program links
  only the pipe link and the process guard.
- **The reaction wheel's motor drive model** (slice FIL-14). The motor
  is one winding with resistance, inductance and back-EMF. The drive
  runs in voltage or current control and has a duty limit, a driver
  current limit and the bus headroom. A current sensor adds noise and
  a step size. Basilisk has no such model, so it is the app's own.
