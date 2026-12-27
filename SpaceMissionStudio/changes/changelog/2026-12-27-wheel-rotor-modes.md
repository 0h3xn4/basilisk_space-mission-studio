### Added

- **Wheel rotor modes in the wheel imbalance jitter** (second-pass 42
  review, I42-38). A reaction wheel can give the radial and rocking modes
  of its rotor (params `radial_mode_hz` with `radial_damping`, and
  `rocking_mode_hz` with `rocking_damping` and `rotor_inertia_ratio`, in
  the actuator form). Near a mode, the pointing budget's wheel jitter is
  larger, by the published model of Masterson, Miller and Grogan (2002)
  with the gyroscopic stiffening of the spinning rotor. A note says by how
  much. A wheel without these params gives the same jitter as before, and
  no run changes: no Basilisk wheel takes them.
