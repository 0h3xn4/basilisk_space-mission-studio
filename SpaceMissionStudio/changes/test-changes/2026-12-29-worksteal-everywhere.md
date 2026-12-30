## Every parallel suite run steals work (2026-12-29)

- New `tests/test_workflow_worksteal.py`. Each SpaceMissionStudio
  workflow's parallel run of the suite uses `--dist worksteal` and a
  durations report. Before the change it failed on the crash-loop
  workflow (decision CI-14).
