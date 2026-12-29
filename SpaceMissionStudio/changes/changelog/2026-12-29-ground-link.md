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

- **A ground tool can send commands to a run** (ground link, milestone 3).
  With `--ground-commands`, a run takes commands to tell the flight software
  which wheels it may use, to switch an instrument or the transmitter, and
  the commands of a flight software program (`sil`). The run checks and
  answers each one. It writes them into a record, and `--repeat-commands`
  gives the same results again, bit for bit. A comparison of two runs shows
  whether commands took part.
- **The scenario file says which packets go out and how often** (ground
  link, milestone 3; schema version 46). A spacecraft can have a
  `ground_link` with the intervals of its packets, and with names, units and
  ranges for the commands of its flight software program.

- **Files for Yamcs and AIT-Core** (ground link, milestone 4).
  `ground-link files --tool yamcs` writes a configuration folder for the
  Yamcs server, and `--tool ait` the telemetry files of AIT-Core. A plugin
  can add a writer for another tool (`api.add_ground_tool_writer`). The app
  does not start a ground tool and has no part of one.

- **The window has the ground link** (ground link, milestone 5). **Run ›
  Run** has a section **Ground link**: the transport, the port, commands on
  or off, and the files for the ground tool. During the run it shows the
  packets, the commands and the events. **Results › Ground Link** has the
  same tables after the run, and repeats a run with its commands.
  **Scenario › Ground link** sets which packets go out and how often.
- **A how-to for a run in Yamcs** (ground link, milestone 5).
  `docs/user-manual/ground-link.md` goes from a scenario to its telemetry in
  Yamcs. **How-to** on **Run › Run** opens it in the app. The glossary
  explains the words, such as APID and XTCE.

### Changed

- **The telemetry of a SIL run leaves from C++** (ground link, milestone
  2). `sil --telemetry-port` sends the same bytes as before.

### Documentation

- **The ground link in the requirements, the interface document and the
  security analysis** (ground link, milestone 6): SRS-F-33, ICD-13 and S-20.
  A check in the installer builds makes sure that no code of a ground tool is
  in a package.
