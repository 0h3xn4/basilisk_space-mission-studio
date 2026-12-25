## The Qt runtime install has a time limit and retries (CI-8, 2026-12-25)

- **Decision CI-8: every workflow installs the Qt runtime libraries with
  `scripts/install_qt_runtime.sh`.** Each `apt-get` command gets a time
  limit of 120 s, with apt's own retries and network timeouts. A failed
  or stopped attempt runs `dpkg --configure -a` and starts again after
  15 s, three attempts in all. After the last attempt the step fails.
- **Limits and checks.** Each step also has `timeout-minutes: 15` as a
  last limit. The script holds the package list, so the seven steps
  cannot drift apart. `tests/test_install_qt_runtime.py` runs the script
  with stand-ins for `sudo`, `apt-get` and `dpkg`, and checks every
  workflow step.
- **The case.** On 2026-12-25 the Linux test shard 3/4 of PR #545 hung
  in "Install Qt runtime libraries" from 14:16 to 15:19 UTC. Somebody
  cancelled it by hand. The step normally takes 10 s to 2 min.
- **Rejected: only `timeout-minutes` on the step.** It stops a hang but
  fails the job, so the shard still needs a manual re-run.
