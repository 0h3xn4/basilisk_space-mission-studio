## Thermal section version 2 (thermal review R5, 2026-12-17)

- `tests/test_thermal_schema.py::test_each_rule_names_what_is_wrong`: the
  case "a newer section version is refused" uses version 5, not 2, since
  this version reads 2 (decision TW-01), 3 with the case matrix (TW-06)
  and 4 with ray-traced radiation (TW-10). The rule and its message are the
  same; the test is not weakened. `tests/test_thermal_margins.py` also
  checks the refusal of `THERMAL_VERSION + 1`.
