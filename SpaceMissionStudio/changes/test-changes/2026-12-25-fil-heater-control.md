## Firmware in the loop: heater control on the thermal model (slice FIL-34)

- New `test_fil_heater.py`: the interface's signals and sizes. Stepped
  period by period, the plant gives the thermal solver's own answer,
  and the Sun loads a lit face's node with flux times absorptance times
  area.
- With a compiler, the reference firmware passes HTR-01 to HTR-08, one
  test each, and hands a broken heater's demand to its twin. A plain
  thermostat fails the cases that say so.
- New in it: a thermal model that cannot be built ends the case with
  its reason. A heater project is checked against its spacecraft, and
  the wizard offers the heater control. `fil test` runs two cases and
  writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the heater control.
