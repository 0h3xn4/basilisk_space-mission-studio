## The shards' test times measured again (2026-12-30)

- `tests/shard_durations.json` holds the times of develop's runs on
  d21639482 and 5d2b20345 again, for Linux and Windows (`python
  scripts/test_durations.py update`). The file was last refreshed before
  many new tests came in. A test that is missing from it counts as 0.3 s.
- Linux shard 2 of 4 took 58 to 75 min on develop, while the others took
  33 to 45 min. One test that takes up to 29 min,
  `test_the_scripts_of_the_first_templates_give_the_apps_series[05_formation_flying_phasing]`,
  was missing, so it started last. The split from PR 664's estimates added
  to it.
- With the new times, each Linux shard of the same tests holds 164 to 172
  min of test time (before: 145 to 193). Each Windows shard holds 146 to
  152 min (before: 128 to 162). The long tests start first.
