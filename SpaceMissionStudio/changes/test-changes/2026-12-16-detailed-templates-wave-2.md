## Detailed templates, wave 2 (2026-12-16)

- `tests/test_template_claims.py::test_04_two_stations_see_the_constellation_about_33_times_a_day`
  is new. It checks 04's new stations: about 33 passes a day at each, a
  satellite in view about a fifth of the day, the longest wait about 3 h.
- `tests/test_template_claims.py::test_41_velocity_pointing_stays_within_what_the_navigation_errors_imply`
  expects 41's six sun sensors among its sensor kinds. It no longer
  requires a zero Sun-heading error: the error is there, and velocity
  pointing does not use it. Its bounds are unchanged and still derived
  from the template's own errors.
- `tests/test_build_journal.py::test_each_random_model_records_its_seed_and_where_it_comes_from`
  expects a seed for 41's sun sensors too, now that it carries six.
- `tests/test_budgets_schema.py`: template 26 joins the templates made
  to show a budgets section.
- `tests/golden_capture.py`: templates 35 and 36 join `NAVIGATION_STEERED`
  (decision TD-W1-6). They fly 26's spacecraft with its navigation
  errors, so their attitude-driven outputs are compared by count only on
  another standard library.
