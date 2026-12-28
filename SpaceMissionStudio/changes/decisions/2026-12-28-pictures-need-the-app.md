## QAPP-1: a test that makes a picture has the application object first (2026-12-28)

The Earth test of `tests/gui/test_icons.py` failed in three of six runs
of the Windows shard 5/5 on 2026-12-28: twice on `develop` at `d9cc93e`
and once in the release run of 2.35.0 (run 52245320236). Qt's reason was
"Unsupported image format".

Cause: Qt fills its list of image plugins once in a process, at the first
picture. The Qt of the Windows package finds its plugins through
`bin/qt.conf`, and Qt reads that file only when an application object
exists. `test_png_keeps_its_image_and_carries_the_record` in
`tests/test_output_provenance.py` read a PNG without one. From then on the
process had no JPEG reader. The Earth test failed when it ran later in
the same worker. PySide6 from PyPI finds its plugins without `qt.conf`, so
Linux never showed this.

Reproduced on Windows: a JPEG is read when the application object is made
first, and is not read when a PNG was read before it (run 52252753249).
The Earth test passes alone and fails after the PNG test in one process
(run 52253618816).

- The PNG test now asks for `qapp`. `tests/test_pictures_have_the_app.py`
  refuses a test outside `tests/gui` that makes a picture without `qapp`
  or `qtbot`. `tests/gui/conftest.py` makes the application object for
  each test there.
- The app needs no change. `gui/app.py` makes its `QApplication` before
  the first picture. Started on Windows with and without a scenario, it
  has its JPEG reader and draws the Earth (run 52252753249).
- This corrects the reason that ICON-1 gives. No other process held the
  file. ICON-1's second read stays, but it cannot help where the plugin
  is missing. Its log line showed the cause.
