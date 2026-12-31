## The exported scripts are tested with the C++ step modules (2026-12-30)

- CI's C++ job on Linux now runs `tests/test_script_export.py` with the
  step modules in C++, as the installers have them. Before, no job ran
  the exported scripts that way, and that is what users get. Template 05
  runs its whole 90 days there.
- CI's main job runs the same tests with the steps in Python, as a
  source install does. Template 05 is cut to its first 10 days there
  (`PYTHON_STEPS_DAYS`). Its 90 days took up to 29 min, side by side
  with the app's own run of them.
- Measured locally with template 05 cut to 20 days: the exported script
  took 20.6 s with the C++ step modules and 76.6 s without. The app took
  19.2 s and 75.2 s. With the C++ step modules, the whole file took
  3 min on 4 workers here, template 05's 90 days 159 s of it.
- The Linux C++ job may run 65 min (was 50).
- `tests/shard_durations.json` counts the shortened case as 200 s on both
  platforms, so that the main job's shards stay even.
