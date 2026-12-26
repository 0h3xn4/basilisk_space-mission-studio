### Added

- **Wheel motor heat and thermal sensors in the thermal model**
  (thermal review R14, decisions TT-01 to TT-05). A dissipation can take
  the source `wheel:<name>`. It is the heat that a wheel's motor gives
  its mount during the run (a wheel with a motor-thermal model).
  **Heat loads › Thermal sensors** ties a thermal sensor to a node.
  **Summary** then shows, per case, the node beside the sensor's own
  reading over the last orbit (also in `thermal_sensors.csv`).

  Both make the file use thermal section version 7, which 2.30 and
  earlier cannot open. A model without them saves and solves as before.
