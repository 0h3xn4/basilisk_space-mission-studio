## Firmware in the loop: the sensor bench and the Sun sensors (slice FIL-32)

- New `test_fil_sun_sensor.py`: the truth turns exactly at the body
  rate, the sensors' faults act on the readings, and the cells come from
  the scenario. A sensor case refuses an actuator's scale. The
  interface has the design's signals and no padding.
- With a compiler, the reference firmware passes CSS-01 to CSS-07 and
  agrees with `cssWlsEst` on the tumble. A naive firmware fails the
  cases that say so, and a dispersed case runs its Monte Carlo.
- New in it: a Sun sensor project is checked against its spacecraft,
  and the wizard offers the cells. `fil test` runs two cases on
  template 23's cells and writes the report.
- `test_fil_interfaces.py`: the layout, ICD and stub tests also run for
  the Sun sensors, and the padding test checks their header.
