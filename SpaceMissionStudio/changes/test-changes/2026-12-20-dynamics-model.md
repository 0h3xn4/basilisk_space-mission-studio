## The dynamics model on the Environment page (DM-1 to DM-5, 2026-12-20)

New tests only; no existing test changed. `tests/gui/test_dynamics_model.py`
(tolerances shown and written, the force model and its Go to, Explain's
force table), two in `tests/test_scenario_explainer.py` (force terms,
the never-modelled list) and one in `tests/test_config.py` (every
default line reads back once uncommented; small floats written with
their point).
