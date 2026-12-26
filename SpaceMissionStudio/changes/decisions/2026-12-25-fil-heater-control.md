## Firmware in the loop: heater control on the thermal model (slice FIL-34)

- **HT-1 The heater control interface, version 1, drives up to eight
  heaters.** In: each heater's thermistor, each heater's mean current,
  the bus voltage and the power the bus allows. Out: each heater's duty
  and the status bits. **Why:** design section 15.1, P2h. A thermal
  control unit reads thermistors and switches heaters, and the current
  shows a broken heater.
- **HT-2 The plant is the spacecraft's own thermal model.** The bench
  builds the network as the thermal analysis does, lumped or meshed,
  and steps it over each device period with `thermal.solver.integrate`.
  Each heater gives its duty times its power; the model's own
  thermostats are not used. **Why:** the design says the thermal model
  must run in the device task. One model means the test and the
  analysis agree.
- **HT-3 The bench's surroundings are its own, not an orbit's.** The Sun
  loads every facet that faces it, at the case's direction and light.
  There is no shadow of one part on another, no albedo and no planet
  infrared. **Why:** the sensor bench has no orbit. The bench is colder
  than an orbit, which is the case a heater is for.
- **HT-4 A duty is a mean over the period.** It is clamped to 0 to 1;
  NaN counts as 0. **Why:** a node is far slower than a device period,
  so a pulse-width switch acts as its mean.
- **HT-5 The heaters' order is the thermal model's enabled heaters.**
  Heaters on one node share `node_index`, the node's index in the
  network. A thermistor reads what the heater's thermostat would. On a
  meshed node it reads the capacity-weighted mean of its elements.
  **Why:** the firmware can then read a twin thermistor, and the
  reading matches the analysis.
- **HT-6 A case sets the Sun, the light, the body rate, the units'
  dissipation, every node's first temperature, the power allowed and
  the broken heaters.** Bit i of `heater_open` breaks heater i: it gives
  nothing and draws no current. **Why:** these drive a heater's
  demand, and a broken heater is the fault a current sense finds.
- **HT-7 The standard cases suit template 23's two battery heaters.**
  Most are cold and hours long, at 1 Hz. **Why:** the battery changes
  about a kelvin an hour, so shorter cases show nothing.
- **HT-8 A plant that cannot be built ends the case with its reason.**
  A thermal model that the thermal analysis refuses is the case's error.
  **Why:** a bad thermal model is the user's to fix, not a crash.
- **HT-9 Plant parameters.** `noise_degC` 0.05, `bus_voltage_V` 28,
  `power_available_W` 40 and the plausible range -60 to 90 degC. Then
  `max_rate_degC_s` 0.5, `fail_safe_duty` 0.5, `current_fault_fraction`
  0.5, `duty_min` 0.01, `stuck_steps` 60 and `step_max_s` 10. **Why:**
  values a small satellite's thermal control unit uses, and a thermal
  step short against the battery's hours.
