## Proximity operations follow-ups (2026-12-25)

- `tests/test_relative_motion.py`: three new tests (approach ellipsoid and corridor; the two-impulse plan against the Clohessy-Wiltshire solution and its refusals; a plan from a run flown on two-body orbits) (PX-9, PX-10).
- `tests/test_events.py`: a new test for close approaches, their trace and `missing_kinds` (PX-11, PX-12).
- `tests/gui/test_relative_motion_widget.py`: two new tests (the approach zones as view settings, the rendezvous plan from the cursor).
- `tests/test_trace.py::test_every_event_is_found_again_from_its_trace`: the made-up run also has two spacecraft passing 400 m apart, so it has an event of every kind again, and the closest range is recomputed from its trace. Nothing is loosened.
- `tests/golden/04_walker_constellation.json`, `21_disturbance_torques.json`, `40_continuous_low_thrust.json`, `47_sensor_faults.json`: one close approach event each (docs/changes.md, 2026-12-25).
- `tests/test_config.py`: a case for `results.proximity_event_range_m` (the close approaches of two spacecraft passing 300 m apart). Only a case is added.
