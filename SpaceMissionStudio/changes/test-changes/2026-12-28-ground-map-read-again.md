## The ground map reads its picture again after a failure (2026-12-28)

`tests/gui/test_ground_map.py::test_a_failed_read_of_the_earth_picture_is_logged_and_tried_again`
is new (MAP-1). It paints the map once with a missing picture, then with
the real one. It checks the log line, the cache and that the second image
has the Earth. It failed before the change. No test is weakened.
