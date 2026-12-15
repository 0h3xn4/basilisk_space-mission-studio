### Added

- **For developers: a prepared release can no longer be left
  untagged without notice** (2.25.0 was merged on 2026-12-11 and never
  tagged). The workflow "SpaceMissionStudio release guard" checks that
  each dated CHANGELOG section has its tag and a published release. It
  runs every day and after each push, tag and release. Until then one
  issue names the release for the owner; from the next day the run fails
  and the issue gets a daily reminder. A release that will never be
  tagged is listed with its reason in `packaging/withdrawn_releases.txt`.
  The guard never tags or publishes, and the app is unchanged.
