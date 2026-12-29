### Added

- **The ground link's packets have a description** (ground link, milestone
  1). `spacemissionstudio.ground_link` describes the packets of a run. They
  hold the ports of the flight software and the state of the spacecraft and
  its parts. It writes them as a file in XTCE 1.2, with units and alarm
  limits. The page is `docs/models/ground-link.md`.
- **The installers build the ground link's part in C++** (ground link,
  milestone 1). It is an extension of Basilisk that makes the packets in a
  run.
- **A run sends its telemetry to a ground tool** (ground link, milestone
  2). `run --ground-link tcp:10015` sends CCSDS space packets to a tool on
  this computer while the run goes on, over TCP or UDP. The tool also gets
  the events of the run as they happen. `ground-link files` writes the
  files that the tool needs, and `ground-link describe` lists the packets.
  `sil` has the option too. The API has `api.run(..., ground_link=...)`,
  `api.ground_link_files` and `api.ground_link_description`. The results of
  a run are the same with the link and without it.

### Changed

- **The telemetry of a SIL run leaves from C++** (ground link, milestone
  2). `sil --telemetry-port` sends the same bytes as before.
