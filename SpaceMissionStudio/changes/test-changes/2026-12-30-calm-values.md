## The calmer card of values in the 3D view (2026-12-30)

- `cpp/tests/test_view3d.cpp`: the sheets have no heading rows now, so three
  tests count fewer rows. The numbers that they compare are the same.
- `theSheetsKeepInsideTheView` opens the orbit's section first. Closed, both
  sections are small enough for the low view of the test. It also checks that
  a section without room is drawn closed.
- New: a click opens only the section that it hits, and a drag turns the view
  and opens nothing.
- `cpp/tests/test_native_view3d.py`, new: a click in the app's window opens a
  section, the menu entry follows, and the next view has it open. The test of
  Copy values now checks that all values are in the text, with the card
  closed.
- `tests/gui/test_mission_view.py`: the test of the menu entries has
  **Every value** too. It found that `Shift+V` did not work after `V` was
  pressed twice; that is fixed.
