### Changed

- **For developers: records no longer make pull requests conflict.**
  A pull request writes its CHANGELOG entry, decisions and test changes
  as new files in `changes/` (`changes/README.md`), not by editing `CHANGELOG.md`, `docs/DECISIONS.md` and
  `docs/ui/TEST_CHANGES.md`. `python packaging/records.py release X.Y.Z`
  puts them into the documents at the release. The SUITP and SVS
  test-case lists and the SDD component table are regenerated at the
  release, not in each pull request. The release check refuses a release
  while a record file waits or a listing is out of date. The app is
  unchanged.
