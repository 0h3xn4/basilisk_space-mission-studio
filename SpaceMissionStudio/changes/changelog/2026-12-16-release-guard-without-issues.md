### Fixed

- **For developers: the release guard works with Issues turned off.**
  This repository has Issues off. So from the 2.27.0 merge on, the
  guard failed on GitHub's refusal (HTTP 410), not on the release. Now
  it opens its issue only where Issues are on, and a failed write never
  decides the run. Otherwise the run summary holds the report: a
  warning on the release's day, then a failed run that names it. A
  clean `develop` stays green.
