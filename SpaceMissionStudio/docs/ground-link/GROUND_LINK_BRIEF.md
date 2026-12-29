# Brief: a neutral ground link in SpaceMissionStudio

You are working in `0h3xn4/basilisk_space-mission-studio`. I am the repository owner. Read `SpaceMissionStudio/CLAUDE.md`, `SpaceMissionStudio/CONTRIBUTING.md` and `SpaceMissionStudio/docs/developer/README.md` first. They apply to this task, except where this brief says otherwise.

## 1. Goal

SpaceMissionStudio (SMS) can send the messages of a flight software in the loop as CCSDS space packets to a UDP port, and it writes an XTCE file that describes them. This is one-way, it covers the flight-software ports only, and no test runs it against a real ground tool.

Make this a complete **ground link** that depends on standards and on no ground tool:

1. **Telemetry.** A run sends its telemetry as CCSDS space packets: the flight-software ports, the state of the spacecraft, and the events of the run. A ground tool follows the simulation time, also when the run is faster than real time.
2. **Commands.** A ground tool sends CCSDS command packets to the run. SMS records each command with its simulation time, so that a replay gives the same run.
3. **One description.** One XTCE file describes all packets and commands. A ground tool needs this file and, at most, a small configuration.
4. **Writers.** For each ground tool that SMS supports, a small optional writer makes the configuration files of that tool.

Why: an operations team can then see and command a simulated spacecraft in the same ground tool that it uses in flight, for training, for the test of displays and limits, and for the rehearsal of a plan.

A user who never uses the ground link must see no change in any result.

This brief keeps two rules of the project:

- **SMS stays neutral.** SMS depends on standards, not on one ground tool (section 3).
- **SMS must not use Python for any time-critical feature** (section 6.9).

## 2. How this task runs: an approval gate

This task has two phases. **The gate between them overrides the "Work until the task is complete" rule of `CLAUDE.md`.**

- **Phase 1: trial and design.** You read the SMS code and the ground tools, repeat and extend my measurements (section 5), and write the design and the milestone plan (section 8). You open one pull request with the documents and the trial folder, do not merge it, and stop. Phase 1 adds no production code, no schema change and no dependency of the app.
- **Phase 2: implementation.** It starts only after I approve the design in writing. Then the autonomous workflow of `CLAUDE.md` applies again, milestone by milestone (section 9).

## 3. Decisions already made

Do not reopen these. If one proves unworkable, stop and tell me why, with the alternatives (section 10).

| Topic | Decision |
|---|---|
| Neutral | The interface of SMS is made of standards: CCSDS space packets on UDP or TCP, and XTCE. A ground tool that reads these can connect. SMS needs no ground tool to work. |
| No ground tool code in SMS | No library, source or binary of Yamcs, AIT, COSMOS or any other ground tool goes into the repository or the installers. SMS exchanges packets with a ground tool and nothing else. Thus no licence of a ground tool applies to SMS. |
| Writers | A writer makes the configuration files that one ground tool needs. It writes files only. Each writer is optional, and the link works without it. A new writer must not need a change in the core. |
| Ground tools | Not changed and not hidden. The user installs and starts the ground tool. SMS does not start, manage or embed it. |
| Project rule on Python | SMS must not use Python for any time-critical feature. The telemetry link and the command link are C++ (section 6.9). |
| Repeatable runs | A command from a ground tool arrives at a time that the run does not control. SMS records each command with its simulation time. A replay of the record gives the same run. |
| Relation to the cFS interface | The cFS interface has its own brief (`docs/cfs/CFS_BRIEF.md`, if it is in the repository). The two links share the packet and transport code in C++. The cFS message layout is one more output format of the same description, not a dependency. Do not do the shared part twice. |
| Workflow | Trial and design first, then stop for my approval (section 2). |

## 4. Owner authorisations

These are exceptions or clarifications to the hard rules of `CLAUDE.md` and to earlier decisions. Record each one you use in the decisions file.

- **Decision TLM-3 ("Out only").** I reopen it. Commands from a ground tool are allowed in a run that the user starts for this purpose, with the record of section 6.3. A run without the command link stays as today.
- **Decisions TLM-1 and FSX-5.** The packet layout may change if a standard needs it (section 6.1). Give each layout a version, and keep the old layout readable or say exactly what breaks.
- **Decision TLM-2 ("This computer only").** It stays. A ground tool on a different computer needs a new purpose in `spacemissionstudio/network.py`. Design it in Phase 1 (section 6.6). Do not build it before I approve it.
- **Workflows.** You may change the SMS workflows in `.github/workflows/spacemissionstudio*.yml`. A CI job may download a pinned release of a ground tool and run it, for tests only. Nothing of a ground tool goes into the repository or a package. Check each licence from the licence text.
- **Dependencies.** None new in the app. Test-only tools in CI are allowed, pinned.
- **The statement "SpaceMissionStudio has no direct link to other mission tools"** (README, "Related tools"). Update it and the documents that repeat it.
- **Golden files.** No exception. The golden files of the existing templates stay byte-identical.

## 5. What I already know (verify it, the code moves)

I read the code and ran tests on one Linux computer on 2026-12-27. Treat this as a starting point, check each item, and correct the design where the code says otherwise.

**SpaceMissionStudio** (commit `795bbc3`, version 2.34.0):

- `spacemissionstudio/fsw_export/packets.py`: one CCSDS space packet for each port. A packet is the 6-byte primary header, the simulation time as a big-endian unsigned 64-bit count of nanoseconds from the start of the scenario, one byte that is 1 when the port is written, and the fields big-endian without padding. APIDs start at `0x100`.
- `spacemissionstudio/fsw_export/machine_icd.py`: `icd.xtce.xml` in XTCE 1.2 (namespace `http://www.omg.org/spec/XTCE/20180204`). It has telemetry only. The root container is `CCSDSPacket`. A parameter name is `<port>__<field>_<index>`.
- `spacemissionstudio/sil/telemetry_link.py`: the packets go to a UDP port on 127.0.0.1, one set for each simulated second by default, the next port for each further spacecraft, none in a Monte Carlo batch. It is Python and one-way. Decisions TLM-1 to TLM-7 and FSX-5 in `docs/DECISIONS.md` give the reasons.
- The tests read the XTCE file with their own small reader (`tests/test_fsw_starters.py`). No test uses a real ground tool.
- SIL contract version 3 has named commands with up to 16 numbers. A run records them in `commands.txt`, and `replay --commands` sends them again at the same steps (`spacemissionstudio/sil/commands.py`).
- Only the flight-software ports go out. The state of the spacecraft (orbit, attitude, power, wheels, data) and the events of a run (`spacemissionstudio/engine/events.py`) do not.
- `spacemissionstudio/operations/exports.py` writes the command schedule of a plan as JSON and CSV, as a planning product.
- `spacemissionstudio/network.py` refuses each non-local address outside a permitted purpose, with a Python audit hook. It does not see sockets that native code opens.

**Tests that I ran.** I made the XTCE file and the packets with the SMS code itself, for three ports with real Basilisk layouts (`NavAtt`, `CmdTorqueBody`, `AttGuid`). The capture was hand-made, because Basilisk was not installed. Repeat the tests with a real export.

| Test | Result |
|---|---|
| Yamcs 5.14.3 (release package) loads the SMS XTCE file | 36 parameters, 4 containers, 0 commands, no error |
| Yamcs gets 180 SMS packets on a `UdpTmDataLink` | All 180 arrived and are in the packet archive. The values that I checked were correct |
| A second, independent reader (`space_packet_parser` 6.2.0, BSD-3-Clause) loads the same XTCE file and reads one packet | The APID, the time and the three values were correct. Its XTCE validation reported the file as valid |
| Faster than real time | SMS sent 590 s of simulation in 3 s. The Yamcs mission time followed the packets |
| An event and a timeline item through the Yamcs HTTP API | Both were stored with the simulation time |

**The Yamcs configuration that made this work.** The SMS manual does not give it.

- The link: `org.yamcs.tctm.UdpTmDataLink` with `updateSimulationTime: true`.
- The packet preprocessor: `org.yamcs.tctm.GenericPacketPreprocessor` with `timestampOffset: 6`, `seqCountOffset: -1`, and a `timeEncoding` of `type: FIXED`, `size: 8`, `multiplier: 0.000001`, `epoch: CUSTOM`, `epochUTC:` the scenario epoch, `timeIncludesLeapSeconds: false`.
- The time service: `org.yamcs.time.SimulationTimeService`.
- The database: `type: xtce` with the SMS file.

**Ground tools and their licences** (check each one again from the licence text):

- Yamcs: the core is AGPL v3, the API and the clients are LGPL. It reads XTCE. Its core also has a cFS packet preprocessor and a cFS command postprocessor. The comment in its `SimulationTimeService` says that a fixed start time can make the packets of a second run write over the first run in the archive, and it names instance templates as the solution.
- NASA AIT (`NASA-AMMOS/AIT-Core`, version 3.1.2): MIT. It needs Python 3.10 or 3.11. I found no XTCE support in its repository: it uses its own dictionaries. Not tested.
- NASA Open MCT: Apache 2.0. Displays only. It needs a telemetry source behind it.
- OpenC3 COSMOS: its release notes say that version 7.0.0 replaced the AGPL with the "COSMOS Builder's License".

**Not verified by me. Find out in Phase 1:**

- the tests above with a real export and a real SIL run;
- the Yamcs parameter history (my query returned no rows) and the Yamcs time API (my call failed);
- commands from a ground tool to SMS, end to end;
- a TCP link with no lost packet at high speed (Yamcs has `TcpTmDataLink`, which connects as a client);
- whether a standard CCSDS time code in the packet removes the need for a time configuration in the ground tool;
- whether an AIT writer is possible, and what it costs;
- the timing of a C++ link, and whether the packet and transport code can be one library for this link and the cFS link.

## 6. Requirements

Names of new fields, files and pages below are suggestions. Choose names that fit the existing code and say so in the design.

### 6.1 One neutral description of the packets

- One source in SMS defines every telemetry packet and every command. The XTCE file, the encoders, the decoders and each writer come from this one source.
- **Telemetry packets:** the flight-software ports (as today), new packets for the state of the spacecraft, and one packet for the events of the run. Propose the state packets from the result series that SMS already has. The user can select which packets go out and at which rate.
- **Commands:** XTCE `CommandMetaData` for the commands that the run takes, with names, arguments, units and ranges.
- **Limits:** the limits that SMS knows (for example battery and wheel speed) as XTCE alarm ranges, each with its source in the scenario.
- **Time:** a ground tool must get the absolute time of a packet from the XTCE file alone, or with the smallest configuration. Compare the layout of today with a standard CCSDS time code, and recommend one.
- **Standard first:** the XTCE file passes a validation against the XTCE 1.2 schema, and at least two independent readers read it (section 7).
- The description has a version. A changed layout gets a new version.

### 6.2 Telemetry link

- C++. No Python call occurs in a step.
- UDP and TCP on 127.0.0.1. With TCP, no packet is lost. With UDP, the run counts the packets that it could not send, as today.
- The link works at each speed of the run. The packet time carries the simulation time, so a ground tool can follow a run that is faster than real time.
- The rate limit of today stays (one set for each simulated second by default), and the user can change it for each packet.
- Several spacecraft and Monte Carlo batches: say what the link does, and why.
- The link never changes a result of the run.

### 6.3 Command link

- C++. It receives CCSDS command packets that the XTCE file describes, checks them, and gives them to the flight software of the run: the Basilisk modules, or a SIL program through its command handler.
- Each command gets an answer that a ground tool can read as telemetry: accepted or refused, with the reason and a counter.
- SMS records each command with its simulation time in the form that `replay --commands` reads. A replay gives the same run. The design says how the time of a command maps to a step, and proves that the replay is exact.
- The provenance of a run says that live commands took part, and names the record.
- A command that the description does not have, or with a value out of range, is refused and reported. It never stops the run.

### 6.4 Writers

- A writer takes the description and the scenario and writes the configuration files of one ground tool into a folder that the user chooses. It imports no code of that tool and starts no program.
- **Yamcs writer:** the instance file with the link, the preprocessor, the time decoding with the scenario epoch, the time service and the database, on the base of section 5. It must solve the archive problem of repeated runs. Later, the command link.
- **AIT writer:** only if Phase 1 shows that it is possible at a reasonable cost. If not, say so with the reason.
- A writer is found in the way that SMS finds plugins today (entry points). Give the interface of a writer in the design, so that a user can add one for a different tool.
- A push of data through the API of one tool (for example events or a timeline) is not part of the core. If you propose it, propose it as an optional part of that tool's writer, and say why a packet cannot do the same.

### 6.5 The link in the window: visible and learnable

Follow the design rules of `CLAUDE.md` and `docs/ux-standard.md`. The user must be able to answer these questions at a glance:

| Question | What the window shows |
|---|---|
| Is the link on, and where does it go? | The state, the address and the transport |
| What goes out? | Each packet with its name, APID, rate, count and last time, and its decoded fields |
| What came in? | Each command with its time, its decoded arguments and the result |
| What does the ground tool need? | The XTCE file and the files of the selected writer, with a button to open the folder |
| Is the run repeatable? | Whether live commands took part, and where the record is |

Human factors rules for these pages:

- **Nothing silent.** Each packet type and each command is visible. A refused command shows its reason.
- **Standard names.** Use the terms of the standards (APID, space packet, XTCE, container, parameter). Add each term to the glossary, with a one-line tooltip.
- **Recognition, not recall.** Names beside the numbers. The user can copy both.
- **Errors name the cause and the fix.** For example: the port is in use, no ground tool listens, a command is not in the description.
- **Never freeze.** All link work is off the GUI thread.
- **A first-time path.** A how-to for each supported ground tool, for example "See a run in Yamcs", with the exact steps from a clean computer. A user who knows SMS but not the tool must see the first telemetry with this page only. Say in the plan how you test this.

Every function of the pages is also in the CLI and the Python API.

### 6.6 Network

- Default: 127.0.0.1 only. No change to the rule.
- For a ground tool on a different computer, design one new purpose: one host that the user types, off by default, refused in offline mode, written to the network log.
- The Python guard does not see native sockets. The C++ link must apply the same policy itself and write to the same log. Give the design and the test.

### 6.7 Build, packaging and licences

- The link builds on Linux x86_64 and Windows x86_64 in CI, and is in the installers. Where it is not available, the app says so and everything else works as today.
- SMS contains no code of a ground tool. Add a check to the release checks that proves it.
- Record the licence findings in `packaging/legal/` and `THIRD_PARTY_NOTICES` through their generators.

### 6.8 Records and transparency

Follow the hard rules of `CLAUDE.md`. In particular:

- a schema version step and a migration for each new scenario field, so that every older file still opens;
- a decisions file for this feature, with the changes to TLM-1, TLM-3 and FSX-5, and `docs/changes.md`;
- a page in `docs/models/` for the ground link (the packets, the time, the commands, the limits, the evidence);
- the neutral rule in `docs/developer/architecture.md` ("Design rules");
- the user manual (then `scripts/sync_help.py`), the field help, the glossary, the CHANGELOG, and the compliance documents through their generators;
- the documents name ground tools as examples, not as requirements;
- the writing style of `docs/developer/writing-style.md` for each new document.

### 6.9 The project rule: no Python for time-critical features

**The rule: SMS must not use Python for any time-critical feature.**

- A feature is time-critical when its result or its correct function depends on the time at which code runs. Here: the send of the packets in a step, the receipt of a command and its mapping to a step, real-time pacing, and each time stamp that goes into a timing result.
- Use C++ or C. Python can start, configure and read such a part. Python must not be in its timed path.
- Setup, the description, the XTCE file, the writers, reports and the GUI are not time-critical.
- `sil/telemetry_link.py` is Python today. This work replaces it. The results of a run must stay the same.
- If `docs/cfs/CFS_BRIEF.md` is in the repository, its section 6.11 has the full rule. If the rule is not yet in `CLAUDE.md`, add it there with a decisions entry. This is my instruction as the owner.

## 7. Verification

Set every tolerance from a measurement, and write the measured value next to it. Do not claim a result you have not measured.

- All existing tests pass, none is weakened, and the existing golden files are byte-identical.
- **No effect without the link.** A scenario that does not use the link gives the same results as today, bit for bit.
- **The link does not change the simulation.** A run with the link on, and no command, gives the same results as the same run without the link.
- **Neutral.** The XTCE file passes a validation against the XTCE 1.2 schema. Two independent readers that share no code with SMS read every packet with the XTCE file: one ground tool (Yamcs) and one library (for example `space_packet_parser`). Each value agrees with the value that SMS sent.
- **No ground tool code.** The check of section 6.7 passes.
- **Time.** The ground tool shows each packet at its simulation time, at real time and at a speed of 100 times real time or more.
- **Loss.** With TCP, none of the packets of a long run is lost. With UDP, the count of lost packets is correct.
- **Commands.** A command from the ground tool changes the run. The answer packet arrives. The replay of the record gives the same results as the live run, bit for bit.
- **Writers.** A clean install of the ground tool with only the files of the writer shows the telemetry of a template. Two runs with the same epoch are both in the archive.
- **Timing.** The time for the link in a step, measured. Show that no Python code runs in the step path.
- **Robustness.** No ground tool listens, the port is in use, the ground tool stops during the run, and a command is malformed. In each case SMS keeps running and gives a clear error.
- **Network.** A test shows that the C++ link refuses a non-local address without the purpose.
- **Platforms.** The link builds and its tests run on Linux and Windows in CI.
- **First-time path.** The how-to of section 6.5 is done once from a clean computer, and the steps and the time are recorded.

## 8. Phase 1 deliverables

Follow the pattern of the NEPTUNE work (`docs/neptune/NEPTUNE_BRIEF.md` as the brief, `docs/neptune/NEPTUNE_PLAN.md` as the plan) and of the Renode trial (`docs/developer/renode-trial/`).

1. `docs/ground-link/GROUND_LINK_BRIEF.md`: this brief, unchanged.
2. `docs/developer/ground-link-trial/`: a trial that the app does not use, with a README. At least:
   - my tests of section 5 repeated with a real export and a real SIL run;
   - the Yamcs configuration as files, and the answers to the Yamcs items that I could not verify;
   - a first command from a ground tool to a run, and its replay;
   - the comparison of the time layouts of section 6.1;
   - the result for AIT;
   - a first C++ sender, with its timing.
3. `docs/ground-link/GROUND_LINK_PLAN.md`, the design, with:
   - the architecture, and the code that this link shares with the cFS link;
   - the description of the packets and commands, its version rule, and the proposed state packets;
   - the time layout, with the reason;
   - the command link and the proof that a replay is exact;
   - the writer interface, and the Yamcs writer;
   - the page designs of section 6.5 and the network design of section 6.6;
   - the test plan of section 7 with the first measured numbers;
   - the milestones, each with its scope, its pull requests, its acceptance tests and a rough size;
   - the risks, and every question that needs my decision, each with your recommendation.
4. One pull request against `develop` with these files. Do not merge it.
5. A short final message: the recommendation, the open questions, anything you could not verify, and the pull request link. Then stop.

## 9. Phase 2 milestones (after my approval)

This is my proposed order. Change it in the plan if you have a better one, and say why.

1. **The description:** one source for packets and commands, the XTCE file with telemetry, commands, limits and time, the state packets and the event packet, and the two-reader test.
2. **Telemetry link:** the C++ link with UDP and TCP, in the CLI and the API, with the tests against a real ground tool in CI.
3. **Command link:** receipt, answer, record and exact replay.
4. **Writers:** the writer interface and the Yamcs writer. The AIT writer, if Phase 1 showed that it is possible.
5. **The link in the window:** all of section 6.5.
6. **Packaging and records:** installers, licences, notices, release checks, user manual, models page, compliance documents. The network purpose of section 6.6, if I approved it.

Each milestone has its own pull request or pull requests and leaves every test green. Do not let a half-finished feature reach a release: merge the milestones into one integration branch and bring that into `develop` with a final integration pull request, unless the plan proposes a safer way and I approve it.

## 10. Stop and ask

In addition to the stop conditions of `CLAUDE.md`, stop and report when:

- a decision of section 3 cannot be met;
- a feature would need code of a ground tool in SMS, or works with one ground tool only;
- a time-critical part cannot be done without Python in its timed path;
- a replay of recorded commands does not give the same run, and the cause stays unknown;
- the work would need a change to Basilisk, to a ground tool, or to an existing golden file;
- a licence blocks the work or cannot be determined;
- a hard rule of `CLAUDE.md` conflicts with this brief in a way that section 4 does not cover.

Report what you found, the options and your recommendation. Do not work around the problem.

## 11. Out of scope

- A ground tool in the SMS installers, and a start or a control of a ground tool by SMS.
- An embedded view of a ground tool in the SMS window.
- Displays, procedures and scripts inside a ground tool.
- The CCSDS frame layer, link security, and file transfer (CFDP).
- The full Packet Utilization Standard.
- Radio and ground station hardware.
- The cFS interface (its own brief), except for the shared code.
- Changes to how a run without the link computes.

The design should not make any of these harder to add later. Name the ones that would be cheap to add.

## 12. Final report of each phase

As `CLAUDE.md` requires: what changed, the pull request links, the decisions you made, the measured numbers, and anything that was blocked or left unverified.
