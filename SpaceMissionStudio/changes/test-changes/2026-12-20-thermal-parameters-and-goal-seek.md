## Named parameters and goal seek (GS-01, 2026-12-20)

- `tests/test_thermal_schema.py`: `test_each_rule_names_what_is_wrong` refuses section version 10 instead of 9, because version 9 is now read (decision GS-01). The rule and its message are unchanged.
