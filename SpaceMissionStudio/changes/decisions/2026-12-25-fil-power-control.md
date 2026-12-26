## Firmware in the loop: battery and solar charge control (slice FIL-33)

- **PB-1 The power control interface, version 1, controls a
  battery-dominated bus.** In: each cell's voltage, the battery's
  current and temperature, the bus voltage, the array's and the loads'
  currents and the connected sections. Out: the charge current set
  point, one switch bit per array section and the status bits. **Why:**
  design section 15.1, P2g. These are the signals a small satellite's
  charge controller reads and drives.
- **PB-2 The bus voltage model is SpaceMissionStudio's.** The bus is at
  the battery's voltage: each cell's open-circuit voltage plus its
  resistance times the current. A connected section gives its power
  over `section_voltage_V` as current. The loads come first, the
  battery gets at most the set point and the shunt burns the rest.
  **Why:** the design names this model as new. A direct energy
  transfer bus with a shunt is the common small satellite layout.
- **PB-3 Basilisk's `simpleSolarPanel` and `simpleBattery` are the
  plant's parts.** The panel is the spacecraft's `power` section, lit
  at the case's `sun_angle_deg` and shadowed by the light. The battery
  stores the bus model's battery power over each period. **Why:** design
  section 15.1 names these modules.
- **PB-4 The cells are bottom-balanced lithium-ion cells.** Each cell's
  capacity spreads evenly about the mean; empty together, the smaller
  cells fill first. Past full a cell's voltage climbs 2 V per unit of
  charge. **Why:** a charger that watches the mean voltage then
  overcharges the smallest cell, which is the bug the top of charge
  case must catch.
- **PB-5 The array is off until the firmware's first step.** At 0 s
  the loads draw on the battery alone. **Why:** a controller decides
  the switches before any array current flows.
- **PB-6 The power section is the group's one unit.** A power project
  names no devices; its spacecraft needs a `power` section. A fault's
  `unit` is one of up to eight cells. **Why:** one firmware controls
  the whole bus.
- **PB-7 A power case's profile sets the truth.** The signals are
  `sun_angle_deg`, `illumination`, the body rate, `load_W` beyond the
  idle load, `battery_temp_degC` and `initial_soc`, read at 0 s.
  **Why:** these are the conditions a charge controller meets in
  orbit.
- **PB-8 The bench's kits may write their own messages first.** A kit's
  `prepare` runs before the modules each step, and once before the
  simulation starts. The power kit points its panel's Sun there.
  **Why:** the panel's Sun follows the case's angle, not the sensors'
  Sun.
- **PB-9 The standard cases.** PWR-01 to PWR-06 check charging in
  sunlight, the top of charge, an eclipse, a cold battery, an empty
  battery and the step time. PWR-07 and PWR-08 zero one cell's reading
  and flip bit 30 of another. **Why:** they cover constant current,
  constant voltage, the shunt's limit and the protections.
- **PB-10 By default the shunt may burn up to 120 watts.** One section
  of template 23's panel gives about 100 watts. **Why:** with whole sections the
  shunt must burn up to one section's power, so a lower limit fails
  every firmware.
