## Pipeline graph test: measured in the app's look (2026-12-20)

`test_pipeline_view.py::test_graph_shows_the_lane_graph_in_place_of_the_table`
failed on the Windows runner (platforms 3/5 of PR 533, twice): a module's
class read "MrpFeed…k · FSW" instead of "MrpFeedback · FSW". The graph
elides that text to its box in the app's caption font (Inter). The bundled
fonts are registered only when the theme is applied. In a worker where no
earlier test applied it, Qt drew the text in a system font. The Windows
runner has no Inter, and the fallback was too wide for the box.

The 40 tests each failing worker ran before it (listed in the CI log)
include none that applies the theme; develop passed with another order.
The Windows fallback font itself could not be checked here (no Windows
machine). On Linux, with the system's Inter hidden from fontconfig, the
test's font resolved to DejaVu Sans without the theme and to Inter with it.

- The test now takes `app_look` (the app's theme, restored afterwards), as
  the other tests that measure text do.
- New check in it: the class text's font resolves to the bundled UI font.
  It fails without `app_look` when the system has no Inter. Its other
  checks are unchanged.
- No app code changes.
