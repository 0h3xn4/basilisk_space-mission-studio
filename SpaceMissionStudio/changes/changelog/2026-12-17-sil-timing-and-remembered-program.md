### Changed

- **Honest SIL timing** (FSW review SW-04, FSW-UX-10). The comparison's
  tile now says **Jitter (p99 - p50)**, not a standard deviation that a
  few host stalls made ten times the p99. A new **Timing** tab lists
  the mean, p50, p99, maximum and jitter of the host round trip and of
  the program's own step time, with a histogram of the round trips on
  log axes, and says that these are times on this computer. The report's
  JSON is unchanged (`jitter_s` stays the standard deviation).

### Added

- **The SIL form remembers your last run** (FSW review SW-09,
  FSW-UX-14). The program, link, step deadline, step timeout and
  "Start through" of the last SIL run come back for the same scenario
  and spacecraft. They are kept in the app's settings, not in the
  scenario file. The trust tick is not kept. A new **Kind** row says
  which program is chosen: the export's own `fsw_host`, your adapter
  build, or your own program.
