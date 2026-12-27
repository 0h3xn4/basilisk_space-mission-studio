## The fork takes the original Basilisk's new commits (CI-11, 2026-12-27)

The owner asked on 2026-12-27 for the fork to have the same status as the
original repository, AVSLab/basilisk. The merge brings in its 248 commits
from 2026-11-11 to 2026-12-26 (`5a0d0a7bb`), with Basilisk 2.13.0 and the
start of its 2.14 beta cycle.

- **The app does not change.** It runs on the `bsk==2.12.0` and
  `bsk-opnav==2.12.0` wheels, not on the sources in this repository. The
  pins stay, so simulation results stay the same. A move to Basilisk
  2.13.0 is a separate requalification
  (`docs/developer/upstream-sync.md`), and the owner decides on it.
- **Decision CI-11: "Retry hosted runner acquisition" runs in the original
  repository only.** This workflow is new in the original. On each pull
  request it watches "Pull Request" and "Canary Build", and it starts them
  again when GitHub gave them no runner. Both are turned off here (CI-2,
  CI-6), so its job has the condition
  `github.repository == 'AVSLab/basilisk'`, as the macOS job of
  `pull-request.yml` has. **Why:** here it would hold a runner for some
  minutes on each pull request, with the right to start workflows, and
  find nothing.
- The other choices of the fork stay: no macOS jobs, the longer time limit
  of the Windows build, and each action pinned to a full commit (audit
  2026-12 BLD-09), the new ones too.
