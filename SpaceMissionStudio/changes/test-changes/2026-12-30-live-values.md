## The missing values of the 3D view's card (2026-12-30)

- `tests/golden/15_celestial_body_pointing.json`: one series and the seed name
  of its recorder are new. No number that was there has changed.
- `tests/test_target_pointing.py`, new: the angle against a case worked out by
  hand, for a body and for a ground station, and the series of a run.
- `tests/test_live_readings.py`, new: from the samples of the probe to the rows
  of the card, without Basilisk.
- `cpp/tests/test_native_live_view.py`: the rows of the card during a run are
  those of its results, at each sample. The runs have a battery and a memory,
  a tank, a controller, an impulsive burn, and segments. No step of a run calls
  Python for them, and the readings change no result.
- `cpp/tests/test_view3d.cpp`: the pointing error at the central body and at a
  ground station, and rows that grow with the frames of a live run.
