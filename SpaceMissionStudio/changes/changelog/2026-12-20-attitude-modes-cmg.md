### Added

- **Spin-stabilised and momentum-bias attitude modes** (scenario schema
  18; 42 review I42-09). Choose **Spin-stabilised** as the FSW mode to
  spin a spacecraft about an axis at a set rate, damp its nutation and
  turn its spin axis toward an inertial direction or the Sun, with
  thrusters or an ideal torque. Choose **Momentum bias (nadir)** for a
  nadir-pointing spacecraft with one biased wheel: the wheel holds pitch,
  and magnetic torque rods, if fitted, steady roll and yaw and keep the
  wheel at its bias speed. New series `<sc>.spin.rate`, `.axis_error`,
  `.nutation`, `<sc>.momentum_bias.pitch_error` and `.roll_yaw_error`.
- **Control moment gyros** (42 review I42-11). Add two or more
  **Control moment gyro** actuators to a spacecraft. They follow any
  pointing mode through Basilisk's VSCMG model and velocity steering
  law. They need a short dynamics step, which the run and the scenario
  checks give. Catalogue devices: Airbus CMG 15-45S and CMG 40-60S. New
  series `<sc>.cmg_gimbal_angles`, `.cmg_gimbal_rates`,
  `.cmg_wheel_speeds` and `.cmg_singularity`. Existing scenarios give
  the same results; files with the new modes or CMGs open only in this
  version and later.
