## Firmware in the loop: the thruster valves (slice FIL-31)

- New `test_fil_thrusters.py`: the interface's signals and sizes, the
  valve's delays, a short pulse, a low bus and a stuck valve. It also
  checks the drivers' rounding, the thrusters from the scenario and the
  scales.
  With a compiler, the reference firmware passes THR-01 to THR-11 and a
  naive driver fails the cases that say so. The impulse, force and
  torque come from Basilisk's thrust, and another device's scale or
  fault is an error.
- New in it: a stuck valve's switch tells the truth, and a dispersed
  case runs its Monte Carlo. A thruster project is checked against its
  spacecraft and its valve, its saved form leaves out the valve's
  defaults, and the wizard offers the thrusters. `fil test` runs two
  cases on template 11's thrusters and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the thruster valves, and the padding test checks their header.
- `test_fil_magnetorquer.py` and `test_feature_access.py`: a bench
  fault's `rod` is now `unit`.
