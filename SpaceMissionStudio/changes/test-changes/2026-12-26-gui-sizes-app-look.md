## GUI size tests in the app's own look (STUDY-2, 2026-12-26)

- 58 GUI tests in 32 files take `app_look`: each one that compares a
  width, a height or a line count with a limit. Among them is
  `test_template_wizard.py::test_a_hint_goes_under_its_field_rather_than_wrap_to_many_lines`,
  which failed on develop's Windows 3/5 shard on fa7022d (4.5 lines
  against 2.6 at 1000 px).
- Before, these tests measured the font and style that earlier tests in
  the worker had left. With Qt's own Windows style and another font
  left in place, 5 of them failed locally; with `app_look` none does.
- Left out: three tests that only check a height above 0, and the Sky
  View test, which checks a pixel's colour.
- New: `tests/test_gui_size_tests_use_app_look.py` finds each GUI test
  that compares a size with a limit. It fails for one without
  `app_look`, so a new one cannot slip in.
