## Pictures in tests need the application object (2026-12-28)

`tests/test_output_provenance.py::test_png_keeps_its_image_and_carries_the_record`
asks for `qapp`; its checks are the same. `tests/test_pictures_have_the_app.py`
is new (QAPP-1): it refuses a test outside `tests/gui` that makes a picture
without the application object. It failed before the change. No test is
weakened.
