## Thermal worst case and review margins (thermal review R5, TW-01 to TW-05, 2026-12-17)

Thermal wave 2, slice R5 (TH-05, TH-09). The owner's standing permission
(2026-12-13) covers the choices below; the decision card of 2026-12-17
recommended "all opt-in, results unchanged".

- **TW-01 Section version 2, written only when needed.** `margins` is new
  and optional, so `thermal.version` steps to 2 and the scenario schema
  stays at 10. `from_dict` reads versions 1 and 2 as the current one;
  `compact` writes the lowest version that holds what the section sets
  (`required_version`, `VERSION_FEATURES`). Margins at their defaults are
  not written. Rationale: every template saves and hashes as before
  (tests/test_scenario_hashes.py), and an older app refuses only a file
  that uses margins.
- **TW-02 The worst case is over every case.** The coldest and the hottest
  temperature of a node are taken over all cases, not only the cases
  named or preset cold and hot. Rationale: a custom case (safe mode, end
  of life) can drive a node, and nothing is left out by a naming rule.
- **TW-03 One uncertainty margin for the whole model, default 0 K.** It is
  added to the hottest and taken from the coldest temperature, and the
  margins, the status (each case's and the worst case's) and the new
  finding `thermal.margin` use the predicted range. Limit events on the
  Timeline and the `thermal.limit` findings stay on the computed
  temperatures. Rationale: 0 keeps every verdict of earlier versions
  (review D-3); ECSS practice (about 10 K before a thermal balance test)
  is one value in the editor. A per-node margin is left for later.
- **TW-04 No template sets margins.** Rationale: golden files and template
  hashes stay byte-identical (CLAUDE.md hard rule).
- **TW-05 The worst-case table is its own table.** `records.tables`, which
  the golden files read, is unchanged; the record gets
  `results.worst_case` and the exports `thermal_worst_case.csv`. The last
  study (sweep or sensitivity) stays on the page over a solve, goes into
  `thermal.json` as `studies` and saves as CSV; a study of another
  spacecraft is dropped. Interactive plots with eclipse bands (TH-10, Low)
  stay for a later slice.
