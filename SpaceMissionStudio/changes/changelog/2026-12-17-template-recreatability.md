### Fixed

- **Every key a template sets has its own form row** (template
  recreatability audit TR-01). A reaction wheel's **Momentum capacity**
  (`maxMomentum`, set by 19 templates), **Start wheel speed** (`Omega`,
  template 12) and **Motor surroundings temperature**
  (`motor_thermal_ambient_temp_c`, template 20) were shown only in the
  **Advanced: other parameters (JSON)** box, so a user who built such a
  template from a blank scenario had to know to type them as JSON. They
  are now optional rows of the wheel's form, with their units. The file
  format and the results do not change.
