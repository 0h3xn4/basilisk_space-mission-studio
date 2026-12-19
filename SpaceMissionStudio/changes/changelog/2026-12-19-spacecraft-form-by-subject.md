### Changed

- **The spacecraft's page is cut by subject** (workspaces review 2026-12,
  slice W0-1, finding WK-01, decision D-3). Its sections are now Orbit,
  Orbit control and propulsion, Mass and drag, Attitude, Sensors and
  actuators, Navigation, Power, Communications, 3D model and Thermal
  model. "Power / propulsion / link budget" held 13 unrelated groups:
  the RF link and data handling are now in Communications, the momentum
  management in Attitude, station keeping, the formations, constant
  thrust and the fuel tank in Orbit control and propulsion, optical and
  landmark navigation in Navigation. The flexible solar arrays moved from
  "Orbit / mass" to Power, the initial attitude to Attitude, comms
  pointing and the navigation errors from "Attitude control" to
  Communications and Navigation. "Budget (AD10)" is the last group of
  Orbit control and propulsion. The fields, the scenario file and the
  results do not change; only the section that shows a field does.
- **Orbit only: the Power section says why it is empty.** The power
  system and the arrays need the attitude, so in Orbit only the section
  says so and offers **Switch to Full attitude**, as Thermal model does.

### Fixed

- **A form's fields start at one x also beside a drop-down in the label
  column** (the orbit's True anomaly / Mean anomaly choice). Before, the
  Orbit page put Name and the orbit's fields at two x.
