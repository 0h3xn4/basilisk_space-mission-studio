## B-dot detumble (2026-12-27)

`tests/test_detumble.py` is new (BD-1 to BD-8). It checks these:

- the law and the published gain against hand values;
- the split over the rods and its common scale;
- the state machine and its hold time, and the step notes;
- the scenario checks, the migration and the series names;
- a run from template 13 at 7.1 deg/s that hands over to the wheels;
- a run that warns `detumble.not_ended`;
- the flight software export, which refuses a detumble.

`tests/test_template_claims.py` gains two tests for template 52, which has
a new golden file. `tests/data/scenario_hashes.json` is recorded again for
schema 37. The existing tests are unchanged.
