## Time-varying loads and heater control (TL-01 to TL-07, 2026-12-20)

Thermal review R7 (backlog package P8). A dissipation was a constant
power or a power-budget load's constant power. A heater had one
thermostat on its own node. Real units switch with the eclipse, the
operations plan and the ground passes, and heater circuits have remote,
redundant and duty-cycled thermostats.

- **TL-01 Thermal section version 8, no scenario schema step.** A
  dissipation's `profile` and a heater's `control` are version 8
  (`VERSION_FEATURES`). A model without them, or with a control that
  sets nothing, writes its old version and hashes as before (TW-01).
  2.30 and earlier refuse a version 8 section with the spacecraft's
  name.
- **TL-02 A profile is a factor on the dissipation's power.** The power
  stays where it was (`power_w` or the power-budget load), so a profile
  works with both. The kinds:
  - `table`: by time from the run's start, linear, repeated every
    `repeat_s`;
  - `eclipse`: `sunlight` and `eclipse` factors, linear in the penumbra;
  - `modes`: a factor per pointing mode of the flown plan, `other` for
    the rest;
  - `contacts`: `contact` and `other`, by any ground station's access.

  A key left out has the factor 1.
- **TL-03 Profiled heat is `Loads.internal_w`.** It goes to the solver
  as the wheel motors' heat does (TT-03). The node's `dissipation` flow
  shows it, and the records get no new column. A case flown on its
  own pass keeps its own eclipse but takes the run's mean factor for
  modes and contacts, with a note.
- **TL-04 Heater control.** `sensor_node` puts the thermostat on another
  node (a meshed node: its capacity-weighted mean). `backup_c` is a
  second thermostat in series: the heater is on only while both are
  closed. `failure` holds the main thermostat stuck closed or stuck
  open, for a failure case through an override. `mode_c` sets set points
  per plan mode; outside them, and without a plan, `on_c` and `off_c`
  hold, with a note.
- **TL-05 A duty cycle averages the power.** `duty` scales the power
  delivered while on, as a switched supply averages it over a period
  much shorter than the nodes' time constants. The heater report and the
  heat flows show the delivered power. Sizing still finds a constant
  power.
- **TL-06 Heater power against the power budget, post-run.** Each case
  with heaters notes their orbit-average power and energy per orbit
  beside the run's mean net battery power. The run's power budget has no
  thermal heater in it. More than that surplus is the finding
  `thermal.heater_power`. The run is not flown again with the heaters.
- **TL-07 Plan modes are the executor's.** `PLAN_MODES` is
  `operations.execution.MODES` in its order, because `<sc>.plan.mode`
  records an index into it; a test keeps them equal.
