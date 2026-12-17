## Thermal wave 2 fields in the field probe (thermal review R5, R6, R8, 2026-12-17)

- `tests/gui/test_field_editability.py`: the page of template 33 claims
  the new records `ThermalMarginsConfig` and `ThermalRadiationConfig`,
  and its mutation `_thermal_wave2` (which still adds the radiative link
  of `_radiative_link`) puts values in the cells the template leaves
  blank: the cases' flight fields, the margins and the radiation
  options. The probe then changes each of them through its widget.
  `ThermalConfig.margins` and `ThermalConfig.radiation` are on
  `NOT_IN_A_FORM`: they are optional records that the Solver page writes
  only when a value differs from the defaults, and the reason names the
  GUI tests that check this. No claim was removed and no check is
  weaker.
