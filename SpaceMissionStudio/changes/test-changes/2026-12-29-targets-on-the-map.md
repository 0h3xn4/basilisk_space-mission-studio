## Targets on the map (2026-12-29)

- `tests/test_target_views.py` (new): the views against plain geometry, the
  same views from a run in pieces, areas, and a place as a target of a
  scenario with and without an operations section.
- `tests/gui/test_map_targets.py` (new): the marks on the map and on the
  globe, the panel of a place, adding and undoing a target, a live run and
  the Timeline.
- `tests/test_footprint.py`: `strip_standpoints` also gives the times.
- `tests/gui/test_plot_items.py`: the colour rules are checked for the new
  event kind too.
- `tests/data/scenario_hashes.json`: the recorded hashes of templates 35 and
  36, which have a camera now. The other templates keep theirs.

No test was removed or made weaker.
