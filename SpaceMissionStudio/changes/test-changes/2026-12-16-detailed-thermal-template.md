## Template 48 added: the template counts (2026-12-16)

Template 48 (a detailed thermal model) is the 48th template. The tests
that count the templates or filter the Home cards count it. No test
checks less than before.

| Test | Before | After | Why |
|---|---|---|---|
| `test_monte_carlo_statistics.py::test_no_template_has_a_false_finding` | 47 templates | 48 | the new template |
| `gui/test_home.py::test_every_template_has_a_card_with_its_type_orbit_and_first_sentence` | 47 cards | 48 | the new template |
| `gui/test_home.py::test_the_filter_narrows_the_cards_and_says_how_many` | "monte carlo" shows 09, 25, 34, 37, 44 ("5 of 47"); cleared, 47 | adds 48 ("6 of 48"); cleared, 48 | template 48's description names its Monte Carlo |
| `test_schema_fields.py::test_used_by_gives_a_field_s_module_attributes_and_those_of_the_objects_above_it` | the hub's mass set in 46 templates | 47 | the new template (31 stays left out of the field usage) |
| `test_golden_outputs.py` | `_SLOW` without 48 | with 48 | its thermal analysis sizes the heaters (about 4 min) |

New: `test_template_claims.py::test_48_the_detailed_thermal_model_ages_warm_and_safe_mode_runs_cold`
(slow), `tests/golden/48_eo_detailed_thermal.json`, and template 48's
hashes in `tests/data/scenario_hashes.json`.
