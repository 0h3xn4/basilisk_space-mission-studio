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
- `tests/gui/test_live_run_3d.py`: the live run goes at 100× real time until
  its checks are done, and then as fast as possible. At 1000× it lasted 8.6 s,
  so on a slow machine it was over before the checks.

No test was removed or made weaker.
