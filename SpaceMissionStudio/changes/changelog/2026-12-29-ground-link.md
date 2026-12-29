### Added

- **The ground link's packets have a description** (ground link, milestone
  1). `spacemissionstudio.ground_link` describes the packets of a run. They
  hold the ports of the flight software and the state of the spacecraft and
  its parts. It writes them as a file in XTCE 1.2, with units and alarm
  limits. The page is `docs/models/ground-link.md`.
- **The installers build the ground link's part in C++** (ground link,
  milestone 1). It is an extension of Basilisk that makes the packets in a
  run. No command uses it yet.
