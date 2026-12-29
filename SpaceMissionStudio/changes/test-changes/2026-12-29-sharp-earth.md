## A sharper Earth in the 3D view (2026-12-29)

- `tests/gui/test_earth_squares.py` (new): the squares of the Earth are
  complete, JPEG, at the right place and the files that are listed.
- `cpp/tests/test_view3d.cpp`, `cpp/tests/test_native_view3d.py`: which
  squares are drawn, a sharper Earth near it, and the widths of the lines.
- `tests/gui/test_payload_editor.py`:
  `test_the_beams_of_a_broadband_antenna_are_drawn` compared the colour of
  a line 1.5 px wide. Where the font puts the line between two pixels, both
  are a mix with the background, and the test failed on Windows by 61
  against 60. It now draws at four times the size, where the line covers
  whole pixels, and the colour must match within 6 instead of 60.

No test was removed or made weaker.
