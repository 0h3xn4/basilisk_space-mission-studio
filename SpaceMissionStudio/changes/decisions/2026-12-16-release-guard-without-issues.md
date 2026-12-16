## Release guard without Issues (2026-12-16)

The release guard (GUARD-1 to GUARD-5) failed on `develop` on
2026-12-16, in runs 49728498107 and 49747178121, after 2.27.0 was
merged. The repository is a fork with Issues turned off, and GitHub
answers HTTP 410 to every write under `/issues`. The run went red on
that, not on the release, and the owner had no issue either. The owner
chose to change the guard rather than turn Issues on.

- **GUARD-6. The guard reports in its run; the issue is an extra where
  Issues are on.** A step reads `has_issues` from the repository. The
  issue step runs only when it is `true`, with `continue-on-error`. If
  a write fails anyway, the result step warns, and the result is still
  the guard's. Where Issues are off, the summary says there is no issue.
- **GUARD-7. The red run is the loud part, and it comes from the
  release.** As in GUARD-2, the run has a warning annotation on the
  heading's date. From the next day it fails with an error that names
  the release, and GitHub mails the failed run. **Why:** a
  repository setting must not turn a clean `develop` red, or hide a
  missing tag. Failing while a release is still on its day would turn
  each release merge red for the minutes before its tag.
