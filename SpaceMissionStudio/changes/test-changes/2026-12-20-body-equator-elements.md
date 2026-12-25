## Orbit elements on the central body's equator (EF-1 to EF-5, 2026-12-20)

- New `tests/test_body_frames.py` (10 tests): the schema's body list
  matches the pole table; frame E is orthonormal with z on the pole and
  x on the node; the pole read through SPICE is pck00010's at J2000 for
  Mars, Eros and the Moon, and the Moon's moves over ten years; the
  field is validated and written only when set; a polar Mars orbit on
  Mars' equator has its normal square to Mars' pole; converting between
  planes keeps the state; a run reports its elements in E and the
  provenance says so; a Monte Carlo spread is drawn around the E
  elements. They fail on the old code (no `element_frame`).
- `tests/gui/test_orbit_ic_widget.py`: the frame-note test becomes
  `test_the_frame_note_says_what_the_elements_are_measured_from_around_another_body`
  (the note now names Element plane); new
  `test_switching_the_element_plane_converts_the_elements_and_keeps_the_orbit`.
- `tests/data/scenario_hashes.json` recorded again: the templates move
  to `schema_version` 17, nothing else in them changes.
- `tests/gui/test_field_editability.py`: `orbit.element_frame` joins
  `NOT_IN_A_FORM`, with the test that drives Element plane. A switch
  converts the other elements, so the strict one-field probe cannot
  claim it. `docs/reference/feature-access.md` gives the same reason
  and the field counts of today.
- `tests/test_osculating_elements.py`: the bare service of
  `test_live_extraction_computes_each_sample_once_and_matches_a_full_pass`
  gets a scenario with no spacecraft record. The element series now ask
  the scenario for the spacecraft's element plane; with none, they stay
  EME2000, as before.
- `tests/test_prince_dormand.py`: the dp87 save test compares the
  saved `schema_version` with `CURRENT_SCHEMA_VERSION`, not 16, so the
  next schema step does not break it.
