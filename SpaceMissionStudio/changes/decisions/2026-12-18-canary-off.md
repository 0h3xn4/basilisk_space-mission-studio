## Basilisk's Canary build turned off (CI-6, 2026-12-18)

- **Decision CI-6: "Canary Build" is turned off in the repository
  settings; its file does not change.** The owner chose it on
  2026-12-18. `canary.yml` builds the Basilisk framework from source
  with the newest dependencies and its documentation, on every pull
  request to `develop`. SpaceMissionStudio installs `bsk==2.12.0` from
  PyPI and does not use that build. "Enable workflow" on the workflow's
  Actions page (Actions > Canary Build > ... > Enable workflow) turns it
  on again. **Why:** after CI-5 the SpaceMissionStudio checks take about
  30 minutes, and Canary, at 37 to 55 minutes, set the pace of every
  pull request. As with "Pull Request" (CI-2), the file stays as
  upstream has it, so a sync with Basilisk stays clean.
