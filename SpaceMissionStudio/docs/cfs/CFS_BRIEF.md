# Brief: a NASA cFS interface in SpaceMissionStudio

You are working in `0h3xn4/basilisk_space-mission-studio`. I am the repository owner. Read `SpaceMissionStudio/CLAUDE.md`, `SpaceMissionStudio/CONTRIBUTING.md` and `SpaceMissionStudio/docs/developer/README.md` first. They apply to this task, except where this brief says otherwise.

## 1. Goal

SpaceMissionStudio (SMS) simulates a spacecraft with Basilisk. It can export the attitude flight software as a C project and fly a program in the loop (SIL). It has no flight executive around that software.

Add an interface between SMS and NASA's core Flight System (cFS, https://github.com/nasa/cFS, Apache-2.0). With it, a user connects a run to a cFS that the user builds and starts. Then:

1. **The flight software of the run is a node on the cFS Software Bus.** cFS sends it commands (from the ground through CI_LAB, or from the Stored Command app). Its telemetry goes on the bus, where the cFS apps use it: Limit Checker (LC), Housekeeping (HK), Data Storage (DS) and Telemetry Output (TO_LAB).
2. **The user sees and operates cFS in SMS.** The apps, the bus messages, the tables, the commands, the events and the cFS time are visible. cFS is not a black box.
3. **SMS writes the cFS configuration for a scenario.** These are table entries and commands only. The user can read each entry, see where it comes from, and change it.

Why: cFS gives the parts around the algorithm that SMS does not have (stored commands, limit checks, housekeeping, data storage, health monitoring, standard ground tools). A user can test a mission's operations concept against a real flight executive, inside the tool that already holds the scenario.

A user who never connects cFS must see no change in any result.

This brief also sets one rule for all of SMS: **SMS must not use Python for any time-critical feature** (section 6.11).

## 2. How this task runs: an approval gate

This task has two phases. **The gate between them overrides the "Work until the task is complete" rule of `CLAUDE.md`.**

- **Phase 1: trial and design.** You read both codebases, build cFS in a scratch folder, repeat and extend my measurements (section 5), build a small trial of the bus link, and write the design and the milestone plan (section 8). You open one pull request with the documents and the trial folder, do not merge it, and stop. Phase 1 adds no production code, no schema change and no dependency of the app.
- **Phase 2: implementation.** It starts only after I approve the design in writing. Then the autonomous workflow of `CLAUDE.md` applies again, milestone by milestone (section 9).

## 3. Decisions already made

Do not reopen these. If one proves unworkable, stop and tell me why, with the alternatives (section 10).

| Topic | Decision |
|---|---|
| Where the new parts live | In SMS. A **cFS bus link** and a **flight software adapter** form the interface between SMS and cFS. SMS puts no app and no other code into the cFS process. |
| cFS itself | Not changed. SMS adds table entries and sends commands. cFS source stays untouched, and SMS works with a cFS that the user builds from the public bundle. |
| One application | The interface is a part of SMS: a run mode, pages in the existing window, commands in the existing CLI. Not a second, different application. |
| Not a black box | The user sees and operates cFS (section 6.5). SMS never hides what it sends to cFS or what it generates for cFS. |
| Project rule | **SMS must not use Python for any time-critical feature.** This rule applies to all of SMS, not only to the cFS interface (section 6.11). |
| Language of the new parts | The bus link is C++. The adapter is generated C. Real-time pacing uses Basilisk's own C++ module `simSynch`. Python is allowed for setup, file generation, reports and the GUI. |
| Form of the bus link | First choice: a Basilisk extension module built with `bsk-sdk` against the installed Basilisk 2.12.0, so that it runs in the Basilisk task with no Python call in a step. Fallback: a C++ library with a C interface and its own thread, in the pattern of `sms_core` (decision CPP-3). Phase 1 decides between them with evidence. |
| Control loop | Stays in SMS. cFS is beside the loop, not in it. A loop through a cFS app of the user is a later extension, and the design must allow it (lockstep by answer, section 6.1). |
| The SIL contract | Stays as it is, for programs that SMS starts. The cFS link is a second, separate link for a cFS that the user starts. |
| cFS in the installers | No. SMS does not ship or build cFS. The user gives the address of a running cFS. |
| Workflow | Trial and design first, then stop for my approval (section 2). |

## 4. Owner authorisations

These are exceptions or clarifications to the hard rules of `CLAUDE.md`. Record each one you use in the decisions file.

- **`CLAUDE.md`.** If the project rule of section 6.11 is not yet in the hard rules of `CLAUDE.md`, add it, with a decisions entry. This is my instruction as the owner. If it is there, do not add it again: use it, and tell me where its text differs from section 6.11. Change nothing else in `CLAUDE.md` without asking.
- **Dependencies.** `bsk-sdk` is allowed as a build-time dependency of the bus link, pinned to the version that matches `bsk==2.12.0`. Check its licence from the licence text. No other new dependency without asking.
- **Workflows.** You may change the SMS workflows in `.github/workflows/spacemissionstudio*.yml`. A CI job may clone `nasa/cFS` at the pinned commit of section 5 and build it on Linux, for tests only. Everything else outside `SpaceMissionStudio/` stays untouched. All new source goes under `SpaceMissionStudio/` (the C++ part under `cpp/`).
- **Basilisk.** An extension is a separate package that links against the unmodified Basilisk. It is not a change to Basilisk. Do not edit, patch or monkey-patch Basilisk.
- **Network.** On one computer the link uses 127.0.0.1 only, and the network rule stays as it is. A link to a cFS on a different computer needs a new purpose in `spacemissionstudio/network.py`. Design it in Phase 1 (section 6.8). Do not build it before I approve it.
- **The statement "SpaceMissionStudio has no direct link to other mission tools"** (README, "Related tools"). With the cFS link this is no longer true. Update the README and the documents that repeat it.
- **Golden files.** No exception. The golden files of the existing templates stay byte-identical. New templates for cFS get their own golden files.

## 5. What I already know (verify it, the code moves)

I read both repositories on 2026-12-27 and ran tests on one Linux computer. Treat this as a starting point, check each item, and correct the design where the code says otherwise.

**SpaceMissionStudio** (commit `795bbc3`, version 2.34.0, Basilisk 2.12.0, Python 3.14, scenario format 36):

- `spacemissionstudio/fsw_export/`: `capture.py` reads the flight software of a spacecraft from the built Basilisk simulation into an `FswCapture`. `generate.py` writes a C99 project with `fsw_init`, `fsw_reset`, `fsw_step` and three port tables (inputs, outputs, telemetry) in `generated/fsw_ports.c`. `catalog.py` lists the 23 exportable Basilisk C modules.
- `spacemissionstudio/fsw_export/packets.py` and `machine_icd.py`: one CCSDS space packet for each port (big-endian fields, 8-byte time in ns, APID from `0x100`), and `icd.xtce.xml`.
- `spacemissionstudio/sil/`: the SIL contract (`templates/SIL_CONTRACT.md`, versions 1 to 3 with commands and events), the session, the bridge (`bridge.py`, a Python SysModel after the last flight-software module), `pacing.py` (Python `time.sleep`), `telemetry_link.py` (packets over UDP to 127.0.0.1, one way). All of this is Python on the simulation side.
- Candidates for the project rule of section 6.11, which are Python today and run in or beside the step of a run: `sil/session.py`, `sil/bridge.py`, `sil/transport.py`, `sil/pacing.py`, `sil/telemetry_link.py`, and the firmware-in-the-loop loops in `fil/` (`closed_loop.py`, `bench.py`, `device_bridge.py`). I did not measure them. Find the full list yourself.
- `spacemissionstudio/engine/mode_manager.py`: changes of pointing mode in Python (a signal past a value for `hold_s`). The export does not take it.
- `spacemissionstudio/operations/exports.py`: the time-tagged command schedule of a plan (8 command names, JSON and CSV). It is a planning product, not telecommands.
- `spacemissionstudio/network.py`: the only way to the network. A Python audit hook refuses each non-local address outside a permitted purpose. It does not see sockets that native code opens.
- `cpp/`: the C++ part. `cpp/core/sms_core.h` is a library with a C interface that Python calls through `ctypes`. `BACKLOG.md` says a rebuild of the app's own part in C++ starts after 2.34.0.
- Basilisk in this fork documents extensions in `docs/source/Extensions/` (`bsk-sdk`, version and ABI tied to one Basilisk release), and has the C++ clock module `src/simulation/simSynch/`. SMS uses neither today.
- A precedent for a trial that is not a feature: `docs/developer/renode-trial/`.

**cFS** (bundle commit `015aaa3` of 2026-12-16, v7.0.2-rc2 "Draco" in the code):

- `make native_std.prep` and `make native_std.install` build the bundle on Linux with Make, CMake and GCC (about 1 min 40 s on 2 cores). It runs from `build-native_std/exe/cpu1` and starts 14 apps. cFS has no Windows host.
- **External access with no cFS change.** CI_LAB (`apps/ci_lab`) takes each UDP datagram on port 1234 as one Software Bus message and sends it on the bus. TO_LAB (`apps/to_lab`) sends each subscribed bus message as one datagram to port 2234 of one destination address. The TO_LAB commands `OUTPUT_ENABLE` (function code 6, a 16-byte address text) and `ADD_PKT` (function code 2) need no code change.
- **Headers.** A command has an 8-byte header (6-byte CCSDS primary header, function code, checksum). A telemetry message has a 16-byte header (primary header, 6 bytes of time, 4 spare bytes). The payload is in the byte order of the host.
- **Measured.** An external program sent 5 messages with the new message ID `0x0900` to CI_LAB. All 5 came back through TO_LAB with the same values.
- **Delay.** With the tables of the sample mission, CI_LAB reads its socket only each 500 ms. The round trip was 179 ms to 371 ms. With one more entry in `sample_defs/tables/sch_lab_table.c` (`CI_LAB_READ_UPLINK_MID` at each tick, `TickRate` 100) it was 0.2 ms to 10.3 ms, median 5.7 ms, none of 150 lost.
- **Lockstep by answer.** The next message went out only after the answer of the last one: 200 of 200 answered, 100 steps each second.
- **Time.** The `SET_TIME` command of cFE TIME (function code 7, seconds and microseconds) set the cFS time to a scenario epoch with no error. The cFS clock and the host clock stayed within 0.1 ms in 21 s on one computer.
- **Limits that I found.** cFS runs in real time only. LC compares integers of up to 32 bits and 32-bit floating point numbers, and starts no action for a stale result. Health and Safety monitors cFS apps only. As the root user in a container, cFS needs `fs.mqueue.msg_max` raised (it was 10) or it does not start.
- Stored Command (SC) has 2 absolute time sequences of up to 1000 commands with a time tag of 1 s, and 4 relative sequences. LC has 176 watchpoints and 176 actionpoints.

**Not verified by me. Find out in Phase 1:**

- whether `bsk-sdk` exists for Basilisk 2.12.0 with Python 3.14, on Linux and on Windows, and whether an extension module can read and write the messages that the flight software uses;
- the timing of the C++ link (jitter of the send time, round trip) and of `simSynch` as the pacing source;
- an SC absolute time sequence that runs at the correct time after `SET_TIME`, and an LC watchpoint with an actionpoint that starts a relative sequence, both with tables that SMS could generate;
- SMS and cFS on two computers, and SMS on Windows with cFS in WSL;
- the message ID plan: which IDs are free in the sample mission, and how a mission configuration changes the header layout and the ID bases;
- whether the Software Bus Network app (SBN) or a different ingest app is a faster or better link than CI_LAB and TO_LAB.

## 6. Requirements

Names of new fields, files and pages below are suggestions. Choose names that fit the existing code and say so in the design.

### 6.1 cFS bus link

- It sends the ports of the flight software as cFS bus messages, with the cFS header and one message ID for each port. It receives bus messages from cFS.
- It reads and writes the Basilisk messages directly. No Python call occurs in a step.
- It stamps each message that it sends and receives with the simulation time and a monotonic clock. A run report gives the round trip and the jitter, as the **Timing** tab of a SIL run does.
- It supports lockstep by answer for one named message pair, with the step deadline rule of SIL (a late answer is a dropped step, and the last command stays). This is the basis for a later loop through a cFS app.
- TO_LAB sends to one address. The link sends a copy of each telemetry packet to a second local port, so that a ground tool can run beside SMS.
- It never blocks the run when cFS does not answer. It reports the state (section 6.5).

### 6.2 Flight software adapter

- Generated C, from the same `FswCapture` and port tables as the export. It gives the flight software of the run its cFS side.
- It takes command packets (message ID and function code) and runs them: the commands that the flight software declares, plus parameter set and dump, enable, disable and reset.
- It sends the telemetry ports, a heartbeat with a counter, and a monitor packet with 32-bit copies of the signals that LC must check.
- It reports its events as a packet that SMS and a ground tool can read.
- The same adapter must work for the Basilisk modules of the run and for a user's own SIL program. Say in the design how.

### 6.3 Time and pacing

- At the start of a run, SMS sets the cFS time to the scenario epoch with the standard time command. The design gives the mapping from the scenario epoch (UTC) to cFS time, with the leap seconds and the cFS epoch of the mission configuration.
- A run with cFS holds real time with `simSynch`. Say what replaces `sil/pacing.py` for this mode.
- SMS shows the difference between the cFS time and the simulation time during the run, and records it.
- State the limit clearly in the app and the documents: a run with cFS takes as long as its simulated time.

### 6.4 cFS configuration that SMS writes

- A message ID plan for the ports and the adapter packets, which the user can change.
- The TO_LAB subscriptions, the one schedule table entry of section 5, a C header and an XTCE file (cFS layout) of the messages, and a command dictionary (name, message ID, function code, arguments).
- Later milestones: the operations command schedule as an SC absolute time sequence, and the mode changes of `ModeManager` as LC watchpoints, actionpoints and SC relative sequences.
- Everything is a file in a folder that the user chooses, in the form that a cFS mission uses (table source files). SMS does not build cFS and does not copy files into the user's cFS tree without a clear action of the user.
- Each generated entry records the scenario field that made it, in the manner of `TRACEABILITY.md`.

### 6.5 cFS in the window: visible, operable, learnable

Follow the design rules of `CLAUDE.md` and `docs/ux-standard.md`. Before you design the pages, read how a ground tool shows cFS (the cFS-GroundSystem tool and the COSMOS plugin in the cFS bundle) and say in the plan what you take from them and what you leave.

The user must be able to answer these questions at a glance:

| Question | What the window shows |
|---|---|
| Is cFS connected, and which one? | The link state (not connected, connected, no answer), the address, and the cFS version from its telemetry |
| What runs in cFS? | The apps, from the cFS telemetry |
| What goes over the bus? | Each message with its ID, name, rate, last time and decoded fields |
| What did SMS send to cFS? | A list of each command with its time, its bytes decoded, and the result from the command counters and events of cFS |
| What does cFS say? | The cFS events, also in the Timeline |
| What is in the tables? | The table entries that SMS generated, each with its source in the scenario |
| What is the time? | The cFS time beside the simulation time, and their difference |

Human factors rules for these pages:

- **Nothing silent.** SMS shows each command before or as it sends it. A set-up step that changes cFS (subscriptions, time) is listed with its result. No hidden retry.
- **Real names.** Use the cFS terms (SC, LC, absolute time sequence, watchpoint, actionpoint, message ID, function code). Add each term to the glossary. A tooltip gives the one-line meaning.
- **Recognition, not recall.** The user picks commands and messages from lists with names. Hex IDs are shown beside the names, and both can be copied.
- **Errors name the cause and the fix.** For example: cFS does not answer, the port is in use, the message layout does not agree, the time difference is large.
- **Status colours for status only**, always with an icon or text.
- **Never freeze.** All link work is off the GUI thread.
- **A first-time path.** A how-to "Connect SMS to cFS" with the exact cFS build steps, the one table entry and a template that works. A user who knows SMS but not cFS must reach a first command and a first telemetry packet with this page only. Say in the plan how you test this.

Every function of the pages is also in the CLI and the Python API.

### 6.6 Stored commands and limits

- The command schedule of an operations plan becomes an SC absolute time sequence. Each entry keeps its link to the plan activity.
- A `ModeManager` transition becomes an LC watchpoint on the monitor packet, an actionpoint with a count that equals `hold_s`, and an SC relative sequence that sends the mode command to the adapter.
- A run can then use cFS in place of the Python mode manager. SMS compares the two (section 7).

### 6.7 Record and replay

- A run with cFS records each message from cFS with its time stamps.
- A later run can replay the record without cFS, so that a result can be repeated and a long plan can be analysed faster than real time. Say in the design what a replay can and cannot reproduce.

### 6.8 Network

- Default: 127.0.0.1 only. No change to the rule.
- For a cFS on a different computer, design one new purpose: one host that the user types, off by default, refused in offline mode, written to the network log.
- The Python guard does not see native sockets. The C++ link must apply the same policy itself and write to the same log. Give the design and the test.
- Say in the documents that CI_LAB takes commands from each sender, so the user needs one computer or an isolated network.

### 6.9 Build, packaging and licences

- The bus link builds on Linux x86_64 and Windows x86_64 in CI, and is in the installers. If it is a Basilisk extension, it is tied to `bsk==2.12.0`: check the version at load and refuse with a clear message.
- Where the link is not available, the app says so and everything else works as today.
- SMS contains no cFS code. Check that the generated files copy none. Record the licence findings in `packaging/legal/` and `THIRD_PARTY_NOTICES` through their generators.

### 6.10 Records and transparency

Follow the hard rules of `CLAUDE.md`. In particular:

- a schema version step and a migration for the new scenario section, so that every older file still opens;
- a decisions file for this feature, and `docs/changes.md`;
- a page in `docs/models/` for the cFS link (what it does, the message layout, the timing, the limits, the evidence);
- provenance of every run with cFS: the cFS version that its telemetry reports, the address, the message ID plan, a hash of each generated file, and the measured time difference;
- the user manual (then `scripts/sync_help.py`), the field help, the glossary, the CHANGELOG, and the compliance documents through their generators;
- the writing style of `docs/developer/writing-style.md` for each new document.

### 6.11 The project rule: no Python for time-critical features

**The rule: SMS must not use Python for any time-critical feature.**

- **What is time-critical.** A feature is time-critical when its result or its correct function depends on the time at which code runs. Examples: real-time pacing, an exchange with an external program in each step, a step deadline, a time stamp that goes into a timing result (round trip, jitter, late steps), a heartbeat, and a link to a program that runs on its own clock.
- **What is not.** Setup before a run, file generation, analysis after a run, reports and the GUI. The GUI has its own rule ("Never freeze" in `CLAUDE.md`).
- **What to use.** C++ or C: a Basilisk module, a Basilisk extension, a library with a C interface, or generated C. Python can start, configure and read such a part. Python must not be in its timed path.
- **New code.** From now on, no change may add Python to a time-critical path. This applies to the cFS interface and to all other work.
- **Existing code.** In Phase 1, find each time-critical path in SMS that is Python today. For each one, give the file, what makes it time-critical, a measurement of its timing (for example the jitter of the pacing and the Python share of a SIL step), and how to move it to C++ or C. Put this list and a migration proposal in the plan. Do not change the existing paths before I approve the proposal.
- **Results stay the same.** A move from Python to C++ or C must not change a computed result. The existing golden files stay byte-identical, and a SIL run gives the same residuals as before.
- **A check.** Propose a test that keeps the rule, in the way that `tests/test_import_layers.py` keeps the layer rule. Say what a script can check and what stays a review item.
- **The record.** The rule is in the hard rules of `CLAUDE.md` and in `docs/developer/architecture.md` ("Design rules"), with a decisions entry that gives the definition above. If an earlier task made this record, do not make it again.

## 7. Verification

Set every tolerance from a measurement, and write the measured value next to it. Do not claim a result you have not measured.

- All existing tests pass, none is weakened, and the existing golden files are byte-identical.
- **No effect without cFS.** A scenario with no cFS section gives the same results as today, bit for bit.
- **The link does not change the simulation.** A run with cFS connected, in which cFS sends no command, gives the same Basilisk results as the same run without cFS.
- **Message fidelity.** Each port that SMS sends comes back from cFS with the same bytes. A ground tool reads the packets with the generated XTCE file.
- **Commands.** A command through CI_LAB reaches the adapter and changes the pointing mode in the run. The result is in the Commands list and the Timeline.
- **Time.** After the set-up, the cFS time equals the scenario time within a measured bound. State the bound.
- **Timing.** The round trip and the jitter of the C++ link, measured and recorded. Show that no Python code runs in the step path.
- **The project rule.** The check of section 6.11 passes. For each existing path that moves from Python to C++ or C: the same results as before, and the timing before and after, measured.
- **Stored commands and limits.** A short plan runs as an SC sequence at the correct times. The safe mode change of template 07 through LC and SC occurs within one LC sample of the change with the Python `ModeManager`.
- **Robustness.** cFS stops during a run, cFS is not there at the start, the port is in use, and a message has a wrong layout. In each case SMS keeps running and gives a clear error.
- **Network.** A test shows that the C++ link refuses a non-local address without the purpose, and that offline mode refuses it with the purpose.
- **Platforms.** The link builds and its tests run on Linux and Windows in CI. The tests with a real cFS run on Linux.
- **First-time path.** The how-to of section 6.5 is done once from a clean checkout, and the steps and the time are recorded.

## 8. Phase 1 deliverables

Follow the pattern of the NEPTUNE work (`docs/neptune/NEPTUNE_BRIEF.md` as the brief, `docs/neptune/NEPTUNE_PLAN.md` as the plan) and of the Renode trial.

1. `docs/cfs/CFS_BRIEF.md`: this brief, unchanged.
2. `docs/developer/cfs-trial/`: a trial that the app does not use, with a README. At least:
   - cFS built at the pinned commit with the one schedule entry;
   - my measurements of section 5 repeated;
   - a first bus link in C++ that sends one real port of one template to cFS and gets one command back, as a Basilisk extension if `bsk-sdk` allows it, and as a C++ library if not;
   - the timing of that link, and the answer to each "not verified" item of section 5 that you could test.
3. `docs/cfs/CFS_PLAN.md`, the design, with:
   - the architecture, and where the link and the adapter enter the run;
   - the choice between the Basilisk extension and the C++ library, with the evidence;
   - the message layout, the message ID plan and the time mapping;
   - the scenario section, with example snippets, and the migration;
   - the page designs of section 6.5, with what you took from the cFS ground tools;
   - the network design of section 6.8;
   - the list of the existing time-critical Python paths, with their measured timing, the migration proposal and the proposed check (section 6.11);
   - the test plan of section 7 with the first measured numbers;
   - the milestones, each with its scope, its pull requests, its acceptance tests and a rough size;
   - the risks, and every question that needs my decision, each with your recommendation.
4. One pull request against `develop` with these files. Do not merge it.
5. A short final message: the recommendation, the open questions, anything you could not verify, and the pull request link. Then stop.

## 9. Phase 2 milestones (after my approval)

This is my proposed order. Change it in the plan if you have a better one, and say why.

1. **Link, adapter and time:** the bus link, the generated adapter, the time set-up and the pacing, in the CLI and the API, with the tests against a real cFS in CI.
2. **cFS configuration:** the message ID plan, the generated files, the scenario section and its migration.
3. **cFS in the window:** all of section 6.5.
4. **Stored commands and limits:** section 6.6.
5. **Record and replay:** section 6.7.
6. **Packaging and records:** installers, licences, notices, release checks, user manual, models page, compliance documents. The network purpose of section 6.8, if I approved it.
7. **Existing time-critical Python paths:** the migration of section 6.11, if I approved the proposal. Propose its place in the order. The SIL side shares the transport and the pacing with the cFS link, so an earlier place can save work.

The rule of section 6.11 and its check are part of milestone 1.

Each milestone has its own pull request or pull requests and leaves every test green. Do not let a half-finished feature reach a release: merge the milestones into one integration branch and bring that into `develop` with a final integration pull request, unless the plan proposes a safer way and I approve it.

## 10. Stop and ask

In addition to the stop conditions of `CLAUDE.md`, stop and report when:

- a decision of section 3 cannot be met (for example, neither form of the bus link keeps Python out of the step path);
- a time-critical feature cannot be done without Python in its timed path, for example because Basilisk gives no native way to it;
- the work would need a change to cFS source, to Basilisk, or to an existing golden file;
- the work would need SMS code inside the cFS process;
- a licence blocks the work or cannot be determined;
- a run with cFS changes a Basilisk result when cFS sends no command, and the cause stays unknown;
- a hard rule of `CLAUDE.md` conflicts with this brief in a way that section 4 does not cover.

Report what you found, the options and your recommendation. Do not work around the problem.

## 11. Out of scope

- SMS apps or modules inside the cFS process, and any change to cFS source.
- cFS in the SMS installers, and a cFS build by SMS.
- The export of the flight software as a cFS app.
- A simulated time source inside cFS (a PSP module), and runs with cFS that are faster than real time.
- cFS on an emulated or real target board. If I ask for this later, the emulator for cFS is QEMU (my choice), with the `pc-rtems` platform of the cFS bundle. The Renode trial for firmware (`docs/developer/renode-trial/`) stays as it is.
- A control loop through a cFS app of the user (only its basis, section 6.1).
- Link security (for example CCSDS SDLS).
- Changes to how a run without cFS computes.

The design should not make any of these harder to add later. Name the ones that would be cheap to add.

## 12. Final report of each phase

As `CLAUDE.md` requires: what changed, the pull request links, the decisions you made, the measured numbers, and anything that was blocked or left unverified.
