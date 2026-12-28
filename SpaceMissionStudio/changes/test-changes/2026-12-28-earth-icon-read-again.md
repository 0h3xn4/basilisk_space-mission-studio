## A failed read of the Earth picture (2026-12-28)

New in `tests/gui/test_icons.py`:
`test_a_failed_texture_read_is_logged_and_not_kept`. The Earth picture is
missing for one icon: the icon has no Earth layer, and the log names the
file. With the picture back, the next icon has its Earth layer. Before the
fix the log said nothing and the failure was kept.

`test_the_earth_shows_land_not_only_ocean` now also fails when an earlier
read of the Earth picture failed in the same process, and names the
reader's reason. A retry that hides the first failure would otherwise pass.
