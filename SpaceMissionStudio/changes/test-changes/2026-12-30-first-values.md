## The first values of the 3D view fit the scenario (2026-12-30)

- `cpp/tests/test_view3d.cpp`: the body rate has a total row now, and the
  closed orbit of the test run has the inclination too. The sheets are taller,
  so `theSheetsKeepInsideTheView` takes its
  heights from the boxes, which depend on the fonts of the machine. The numbers that these
  tests compare are the same.
- New: `theFirstValuesAreThoseTheScenarioIsAbout` checks the six lowest ranks,
  the pointing error for each aim, the partner's distance and a missing
  number. `aStationInViewIsNamed` checks the ground contact.
- `tests/test_scene_values.py`, new: partner, aim and rows of recorded series,
  against numbers worked out by hand.
- `cpp/tests/test_native_view3d.py` and `tests/gui/test_mission_view.py`: the
  attitude reference is "What suits the scenario" at first, so EME2000 and RTN
  are one entry further down. A run without attitude has no such section now.
