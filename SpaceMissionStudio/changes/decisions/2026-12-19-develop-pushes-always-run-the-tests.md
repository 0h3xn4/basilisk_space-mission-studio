## Every push to develop runs the full tests (CI-7, 2026-12-19)

- **Decision CI-7: the `changes` job of `spacemissionstudio.yml` skips
  the tests for a docs-only change on a pull request only. A push to
  `develop` always takes the full path (test shards, quality, Windows
  platforms).** The push's previous commit stays the base of the
  `pre-commit` job. `tests/test_workflow_changes.py` runs the job's
  bash step in a small repository for each event. **Why:** a push was
  classified by its diff against the previous push, and that commit may
  never have been tested. The release check takes any successful run on
  the head of `develop`, so a docs-only run could also clear a release.
- **The case.** On 2026-12-19 #520 merged (c56a207). The docs-only
  records PR #528 merged minutes later (622de83). Its run cancelled the
  run of c56a207 (concurrency) and then skipped every test shard. So
  `develop` showed green with #520 untested.
- **Rejected: develop runs that do not cancel each other.** GitHub
  still cancels a waiting run when a third run arrives. A failed run
  followed by a docs-only merge also still shows green.
- **Rejected: a diff against the last tested `develop` commit.** It
  needs the Actions API and `actions: read` in the calling release
  workflow. It also needs a fallback for API errors.
- **The cost is small.** From 2026-12-12 to 2026-12-19, 3 of the 61
  pushes to `develop` that touched SpaceMissionStudio were docs-only.
  Pull requests keep the docs-only path.
