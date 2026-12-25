## Firmware in the loop: the magnetorquer (slice FIL-30)

- New `test_fil_magnetorquer.py`: the interface's signals and sizes, the
  coil plant in PWM and current mode, the rods from the scenario, and the
  `dipole_max` scale. With a compiler, the reference firmware passes
  MTB-01 to MTB-09 and a naive driver fails MTB-06 to MTB-08. The torque
  is `MtbEffector`'s dipole cross field, and a wheel scale or a fault is
  an error.
- New in it: a rods project is checked against its spacecraft and its
  coil. Its saved form leaves out the coil's defaults, and the wizard
  offers the rods. `fil test` runs two cases on template 23's rods and
  writes the report with the rods and their plots.
- New in it: the rods' faults change what the firmware reads but not the
  truth. The reference firmware finds an open coil and the naive driver
  misses it. A dispersed rods' case runs its Monte Carlo, and the faults
  are checked against the device.
- `test_fil_schema.py`: a wheel case refuses the rods' faults.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the magnetorquer. The padding test checks both headers on 32-bit,
  64-bit and Cortex-M4 targets.
- `test_fil_schema.py`: the copied inputs list each array element.
