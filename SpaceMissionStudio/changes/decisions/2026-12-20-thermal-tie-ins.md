## Thermal tie-ins: wheel motor heat and thermal sensors on nodes (TT-01 to TT-05, 2026-12-20)

Thermal review R14 (backlog package P8). The run's own small thermal
models were not connected to the thermal network: Basilisk
`motorThermal` per wheel and `sensorThermal` per thermal sensor. Post-run first, as
the review proposed.

- **TT-01 Thermal section version 7, no scenario schema step.** A
  dissipation `source` `wheel:<name>` and the list `sensors` (a thermal
  sensor's name and a node) are version 7 (`VERSION_FEATURES`). A model
  without them writes its old version and hashes as before (TW-01).
  2.30 and earlier refuse a version 7 section with the spacecraft's
  name. The refusal test now uses version 8.
- **TT-02 The wheel's heat is what its motor gives its mount.**
  `(T_motor - T_ambient) / R` from the run's recorded motor temperature,
  with the wheel's `motor_thermal_ambient_temp_c` (Basilisk's default
  0 °C) and `motor_thermal_ambient_resistance_w_c`. This is the heat
  that leaves the motor model; over time it equals what the motor makes
  (efficiency losses and friction). It is not taken from the motor's
  heat generation, which the run does not record. The motor's ambient
  stays the run's constant; the network does not feed back (post-run).
- **TT-03 Run-following heat is `Loads.internal_w`.** Each such
  dissipation keeps its share per network node (`Network.profiles`, by
  area on a meshed node, as the constant dissipation). Its heat over
  the case's times goes into `Loads.internal_w`, which the solver
  already takes through `Loads.total()`. The node's `dissipation` flow
  is the constant part plus this heat, so the heat-flow table has no new
  column and other records do not change. A case flown on its own pass
  (R6) takes the run's mean heat, with a note.
- **TT-04 A sensor is compared, not replaced.** The sensor's model is a
  single plate in the Sun; the network node is the unit it is on. The
  solve reports both over the case's last orbit, the summary's window.
  It gives the node's min, max and mean, the sensor's over the same
  time, and the difference of the means. The table `thermal_sensors` is in the
  record and the CSV files only when a model ties a sensor.
- **TT-05 The editor offers what the spacecraft has.** The dissipation
  source list adds `wheel:<name>` for the wheels with a motor-thermal
  model. **Heat loads › Thermal sensors** lists the thermal sensors;
  **Add sensor** takes the first one not yet tied, on the first node,
  or says why it cannot. No template uses them: template 20 (sensor and
  wheel-motor temperatures) has no thermal model, and giving it one
  would change its golden output.
