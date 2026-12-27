## The start-up tests leave WebGL to the tests after them (2026-12-27)

`tests/gui/test_start_up.py` starts Qt WebEngine before it makes a window that
builds its areas later. Without a screen, that window's hidden stand-in
(START-7) switched Qt Quick to software. Then no web page of the process got
WebGL, and `test_the_3d_view_fills_its_width_and_its_note_is_one_line_where_it_helps`
failed when it ran later in the same process.

The app was not affected. With a screen (checked with X11), the same order
gives WebGL. No test was weakened.
