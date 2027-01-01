## The visual review of January 2027 (2027-01-01, LK-1 to LK-22)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/gui/test_look.py` | – | New: the group title, a form narrower than its page, a wrapping row, an empty list, the picture of each template, the side bar at 1280 x 720, the status bar, nine digits, labels of the Sky View, the Customize window, the sort arrow | The fixes of the review |
| `tests/gui/test_home_palette_run.py::test_a_card_is_as_tall_as_its_title_and_kind_and_has_no_buttons` | A card is as tall as its texts | As tall as its texts or its picture, whichever is taller | A card has a picture (LK-10) |
| `tests/gui/test_sky_view_widget.py::test_the_sky_view_shows_the_run_and_follows_the_time_cursor` | Read the heading "Earth exclusion [deg]" on one line | Reads it with its line break as a space | Headings of two lines (LK-12) |
| `tests/gui/test_window_fits_the_screen.py::test_a_page_larger_than_the_window_scrolls` | Opened the Timeline, whose row of kinds was wider than the window | Opens Orbit and lifetime | The Timeline's kinds wrap, so its page is no longer wider (LK-8) |
| `cpp/tests/test_native_style.py` | – | Compares more controls in both looks: a form with labels, a group that is off, a button with an icon | LK-1, LK-2, LK-4 |
