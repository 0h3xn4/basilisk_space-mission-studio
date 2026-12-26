## Thermal page sizes in the app's own look (STUDY-1, 2026-12-26)

- `tests/gui/test_breakout.py`: the Thermal page width test and the
  geometry test take `app_look`. The width limit stays 680 px, and on
  Windows it is 740 px, the width of the geometry test's window. The
  geometry test's rectangles are 560 px and 580 px high, over the page's
  least height (486 px on Linux).
- `tests/gui/test_thermal_views.py`: the screen plot test takes
  `app_look`. Its copy that only added `app_look`
  (`test_the_screen_plots_are_made_at_the_view_s_size_in_the_app_s_look`)
  is removed.
- Before, these tests measured the font and style that earlier tests in
  the worker had left. That gave 739 px on Linux and 914 px on Windows
  for a page of 641 px (develop run on f8bbff7, PR #565, PR #540).
