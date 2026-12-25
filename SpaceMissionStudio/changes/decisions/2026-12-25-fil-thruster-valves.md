## Firmware in the loop: the thruster valves (slice FIL-31)

- **TV-1 The thruster valve interface, version 1, is the valves'
  driver.** In: each thruster's on-time command for the period, each
  valve's position switch and the bus voltage. Out: the times each
  valve's driver opens and closes within the step, in nanoseconds from
  its start, and the status bits. Each per-thruster signal is an array
  of eight; `num_thrusters` says how many are fitted. **Why:** design
  section 15.1, P2b. The templates fly eight thrusters, and fixed arrays
  keep the structs the same for every spacecraft.
- **TV-2 A time at or past the step's end is no edge.** The driver is
  open from `open_at_ns` to `close_at_ns`. `FIL_THR_NEVER` as the open
  time is no pulse; as the close time it keeps the driver open into the
  next step, and an open time of 0 there continues it with no gap.
  **Why:** a valve that fires for several periods must stay open
  across the steps. The outputs also need no state of their own.
- **TV-3 The valve plant has delays, a pull-in voltage and a position
  switch.** `fil/plants/valve.py` steps each valve in the driver's timer
  ticks. The valve opens 5 ms after the open edge if the driver is still
  open then and the bus is at least 20 V; it shuts 2 ms after the close
  edge. Each open edge counts a cycle. **Why:** these are what a valve
  driver must make up for, and the cases must see a driver that does
  not.
- **TV-4 Basilisk's `thrusterDynamicEffector` makes the thrust.** The
  bench steps the hub and the thrusters in ticks of half a millisecond.
  When a valve's future changes, it writes each open valve's time to its close
  as the on-time command; the hub integrates before the thrusters read
  it. The valve's ramps are Basilisk's linear on and off ramps, and its
  own minimum on-time is 0. **Why:** design section 15.1 names this
  plant. In this order a 50 ms command fires for 50 ms and a sixth of a
  tick, as a test showed.
- **TV-5 The device period is a whole number of ticks.** `tick_s` in
  the plant is the valve timer's step and the bench's dynamics step, and
  each edge rounds to it. A project whose period is not a whole number
  of ticks is refused. **Why:** an edge between two ticks has no place
  in the integration.
- **TV-6 The impulse is judged against the impulse the commands asked.**
  The bench records each thruster's impulse in a step and in all, and
  the impulse its on-times asked at full thrust. `impulse_total_Ns[i]`
  follows `impulse_cmd_total_Ns[i]`, so `steady_state_error` with the
  option `percent` checks a pulse train at any rate. **Why:** a pulse's
  tail falls into the next step, so the steps cannot be judged one by
  one.
- **TV-7 Two new scales: `thrust_max` and `period`.** `thrust_max` is
  the full thrust of the thruster the signal's index names; `period` is
  the device period in seconds, so an on-time can follow the rate.
  **Why:** as `dipole_max` for the rods, the cases follow the scenario.
- **TV-8 The thrusters have faults of their own.** They are
  `valve_stuck_closed` and `valve_stuck_open` on one thruster (`unit`)
  or on each, and `bit_flip` of one input. The position switch tells the
  truth, so the firmware can find a stuck valve. **Why:** a stuck valve
  is the thrusters' common failure, and the switch is how drivers see
  it.
- **TV-9 The standard cases are THR-01 to THR-08, the fault cases
  THR-09 to THR-11.** A reference firmware passes all of them. A driver
  that opens for only the on-time gives 5 % too little impulse on 50 ms
  pulses and fails THR-01, THR-05 and the fault cases. **Why:** each case
  checks one thing that the design's valve driver must do.
- **TV-10 A device group is data.** `schema.firmware.DEVICE_GROUPS`
  names, per interface, the one device, the actuators' kind, their
  maximum, the plant's parameters and the fault kinds. The checks, the
  runner, the wizard and the report read it. A bench fault's `rod` is
  now `unit`. **Why:** the rods' special cases would have doubled with a
  third device; `rod` was never released.
