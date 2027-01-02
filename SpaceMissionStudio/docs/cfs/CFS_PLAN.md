# An interface to NASA cFS: design and milestone plan

This is the Phase 1 design for the brief [`CFS_BRIEF.md`](CFS_BRIEF.md)
(owner, 2026-12-27). It follows the pattern of the plan for the
[ground link](../ground-link/GROUND_LINK_PLAN.md). The measurements are in
the [trial](../developer/cfs-trial/README.md). Phase 1 adds no production
code, no schema change and no dependency.

**Status: approved by the owner in writing on 2026-12-29, with the
recommendation of each question in section 17, and built.** Phase 2
followed the milestones of section 15: M1 to M7 are in release 2.38.0, and
M8 is in 2.39.0. The text below is the plan as it was approved.
[cFS on the Software Bus](../models/cfs.md) describes what the app does.

**Contents**

0. [Summary for the gate](#0-summary-for-the-gate)
1. [What was read, built and measured](#1-what-was-read-built-and-measured)
2. [The brief's facts, checked](#2-the-briefs-facts-checked)
3. [Architecture](#3-architecture)
4. [Extension or library](#4-extension-or-library)
5. [Messages, message IDs and sizes](#5-messages-message-ids-and-sizes)
6. [Time and pacing](#6-time-and-pacing)
7. [The flight software adapter](#7-the-flight-software-adapter)
8. [The cFS configuration that SMS writes](#8-the-cfs-configuration-that-sms-writes)
9. [The scenario section](#9-the-scenario-section)
10. [cFS in the window, the command line and the API](#10-cfs-in-the-window-the-command-line-and-the-api)
11. [Record and replay](#11-record-and-replay)
12. [Network, build and licences](#12-network-build-and-licences)
13. [The existing time-critical Python paths](#13-the-existing-time-critical-python-paths)
14. [Test plan and the first measured numbers](#14-test-plan-and-the-first-measured-numbers)
15. [Milestones](#15-milestones)
16. [Risks](#16-risks)
17. [Questions for the owner](#17-questions-for-the-owner)
18. [Decisions taken without asking](#18-decisions-taken-without-asking)
19. [What was not verified](#19-what-was-not-verified)

## 0. Summary for the gate

**Recommendation: build it.** The trial has a run of template 07 on the bus
of a real, unchanged cFS, in both directions. No decision of the brief's
section 3 had to give way.

- **The link works as a Basilisk extension in C++.** It sent 6 ports and a
  monitor message. A command from cFS switched a reaction wheel off in the
  run.
- **No effect on the results.** 0 of 45 series change when cFS is connected
  and sends no command. The same is true when cFS stops during the run.
- **Tables that SMS writes work.** Two stored commands ran at their times. A
  limit of the run started a sequence, and its command changed the run.
- **The time agrees** within 0.2 ms after one correction.
- **One schedule entry in cFS is necessary.** It brings the median round trip
  from about 240 ms to about 5 ms.

**One finding is larger than cFS.** A run that keeps real time lags when the
window computes in the same process. The trial measured a lag of up to
1.5 s. The C++ link cannot cure this, because the app's own models are
Python in each step. In a process of its own, the same run stays within
2 ms. The plan gives each run with cFS its own process (section 3.3).

**Four questions change the plan** (section 17):

- the form of the adapter in a run (Q1);
- the time between a limit and its command (Q2);
- the place of the C++ move for software-in-the-loop runs (Q3);
- the app's Python models in a run at real time (Q4).

## 1. What was read, built and measured

- **The code of the app,** on `develop` at `c70d64dd` (schema 45, Basilisk
  2.13.0): `fsw_export/`, `sil/`, `fil/`, `operations/exports.py`,
  `engine/mode_manager.py`, `engine/live_view.py`, `engine_host.py`,
  `network.py` and `cpp/`.
- **The ground link,** pull request 644 at `ebaee04f`. It is in
  `develop` since 2026-12-29 (`4958d436`). The
  cFS link uses its C++ parts.
- **cFS** at the pinned commit `015aaa3`: cFE, CI_LAB, TO_LAB, SCH_LAB, SC,
  LC, SBN, and the two ground tools of the bundle.
- **Built:** this cFS, the trial link, two programs that measure cFS, and a
  generator for the tables.
- **Measured:** the numbers of section 14, on a cloud computer with 4 cores
  and Linux.

## 2. The brief's facts, checked

| Fact of the brief | Found |
|---|---|
| Version 2.34.0, Basilisk 2.12.0, scenario format 36 | Now Basilisk 2.13.0 and format 45. `bsk-sdk` 2.13.0 is the version to pin |
| `bsk-sdk` for Python 3.14, on Linux and Windows | It works on Linux in the trial. The ground link builds with it on Windows, with GCC (pull request 644) |
| cFS builds with Make, CMake and GCC | Correct: 55 s on 4 cores |
| New messages come back through TO_LAB with the same values | Correct, octet for octet |
| 179 ms to 371 ms with the tables of the sample mission | 8 ms to 487 ms. The read of CI_LAB each 500 ms sets the limit |
| 0.2 ms to 10.3 ms with one more schedule entry | 0.3 ms to 10.4 ms, 150 of 150 |
| One schedule entry is enough | Not fully. `TickRate` 100 makes each other entry 10 times faster. Their rates need the factor 10 too |
| 100 lockstep steps each second | Correct: 100.2 |
| `SET_TIME` sets the time with no error | It is 4 to 7 ms late, because it waits for the next read of CI_LAB. The command `ADD_ADJUST` removes this |
| SC has 2 absolute sequences and 4 relative ones | Correct. The time tag is 1 s, and SC looks for work once each second |
| LC has 176 watchpoints and 176 actionpoints | Correct. A table must have all 176 entries, or LC refuses it |
| The message ID `0x0900` is free | It is free on the first processor. It is the base of the second processor of the sample mission. The plan uses `0x0A00` |
| cFS as root in a container needs `fs.mqueue.msg_max` | Correct |
| `mode_manager.py` changes the pointing mode of template 07 | Template 07 has no mode change. No template has one. M4 brings a new template |
| The COSMOS plugin is in the bundle | Correct, with the Apache 2.0 licence. OpenC3 COSMOS itself is not open source |

### 2.1 The rule on Python, compared with section 6.11

The rule is recorded (NP-1, pull request 636), so the plan does not add it
again. Its text differs from section 6.11 in three places:

- It adds that the rule holds for work in progress too.
- It says that it orders no move of existing code.
- It has no check, and does not say that the golden files and the residuals
  of a software-in-the-loop run stay the same. Section 13 brings both.

### 2.2 Where current rules differ from the brief

The current rules win, as in the ground link.

| Topic | Brief | Current rule, and what the plan does |
|---|---|---|
| The pin of `bsk-sdk` | 2.12.0 | 2.13.0, the version of the app's Basilisk |
| Decisions and changes | Files for the feature | Files in `changes/`. The release collects them |
| Windows build | "Builds in CI" | GCC of MSYS2 only (CPP-5) |
| Forms of a scenario | The design rules | A new form is written in C++ and in Python (CPP-12) |

## 3. Architecture

```
 SMS window or command line          the process of the run                      cFS (the user starts it)
 --------------------------          ----------------------                      ------------------------
 scenario --> tables, IDs            Python, before the run: connects modules
              (files for the user)   C++, in each step:
                                       clock        waits for real time
 pages  <--- samples, messages ---     CfsCommands  takes commands   <-- UDP 2234 -- TO_LAB <-- bus <-- SC, LC,
                                       flight software of the run                               ^       ground
                                       models of Basilisk and of the app                        |
                                       CfsTelemetry ports, monitor   --- UDP 1234 -> CI_LAB ----+--> LC, HK, DS
                                            |
                                            +--- copy, UDP 2235 ---> a ground tool
```

### 3.1 The parts

| Part | Where | Language |
|---|---|---|
| Message layer: headers, checksum, IDs, layout check | `cpp/link/cfs_message.hpp` | C++20, no Basilisk, no socket |
| UDP, the receive thread, the time stamps, the address policy | `cpp/link/transport.*`, shared with the ground link | C++20 |
| Adapter: the commands and their answers | `cpp/cfs/adapter.c`, `adapter.h` | C99, no Basilisk, no socket |
| The Basilisk modules: `CfsCommands`, `CfsTelemetry`, `ModeSwitch` | `cpp/cfs/` | C++ and SWIG, with `bsk-sdk` |
| The clock | `simSynch` of Basilisk | C++ |
| The writers: tables, header, XTCE, dictionary | `spacemissionstudio/cfs/` | Python, before the run |
| The connection to a run, the report | `spacemissionstudio/cfs/session.py` | Python, before and after the run |

### 3.2 Where the link and the adapter enter the run

`SimulationService` gets one optional attribute, as `ground_link` in pull
request 644. With it, the service adds the modules after the random seeds are
assigned. **Without it, nothing is added,** and the run is the run of today.

The order in a step:

1. `CfsStart` acts in the first step only. It sets the cFS time to the start
   of the scenario.
2. `simSynch` waits until the step is due.
3. `CfsCommands` takes what arrived. The adapter runs it. The effect is a
   Basilisk message.
4. The flight software and the models run, as today.
5. `CfsTelemetry` sends the ports that are due, then the monitor message,
   then the sample command of LC.
6. With lockstep, `CfsTelemetry` waits for the answer, up to the deadline.

A command acts in the first step that finds it. The record has this step.

### 3.3 A run with cFS has its own process

**The finding.** Python has one lock for all its threads. Basilisk is free of
it while it steps, but the app's own models need it.

Template 07 calls 194 Python functions in each step. When a second Python
thread computes, each return to Python can wait about 5 ms for the lock. A
step then takes longer than its 0.1 s, and the lag grows. The trial measured:

| Pace | Step after its due time, median | Largest |
|---|---|---|
| The link's C++ wait, nothing else computes | 0.21 ms | 0.60 ms |
| The same, a Python thread computes in the same process | 426 ms | 713 ms |
| `simSynch`, a Python thread computes in the same process | 656 ms | 1516 ms |
| `sil/pacing.py`, a Python thread computes in the same process | 758 ms | 1438 ms |
| The link's C++ wait, the computation is in another process | 0.19 ms | 0.26 ms |

The rows with a second thread change from run to run, up to about twice. An
earlier run of the last row had 1.1 ms as its largest value.

The window of today flies a run in a thread of its own process. Thus a plot
or a page can delay a run at real time by more than a second.

**The design.** The window starts a run with cFS in `engine_host.py`. This
module exists for the C++ window (CPP-2 to CPP-4). It sends progress and
samples to the window through a pipe, and it needs no port. The command line
has its own process already.

### 3.4 What the ground link and the cFS link share

| Shared, in `cpp/link/` | For cFS only |
|---|---|
| The primary header, the sequence counts and the length | The cFS headers after it, the checksum |
| UDP, the receive thread, the address policy | The byte order of the processor |
| The record of commands and its replay | The adapter |
| The table of packets, and the writer of the XTCE file | The tables of cFS |

The shared transport needs four additions. The trial has each one:

- a monotonic time stamp on each message, from the receive thread;
- a copy of each message to a second local port;
- a wait for one message, with a deadline;
- UDP in both directions with separate ports.

### 3.5 What stays cheap to add later

From section 11 of the brief:

- **Cheap:** a control loop through a cFS app of the user. The wait for an
  answer is in the first version, and the step then uses the answer.
- **Cheap:** the export of the flight software as a cFS app. The adapter is C
  without Basilisk, and it knows only messages and a table.
- **Cheap:** cFS on an emulated board (QEMU with `pc-rtems`). For the link it
  is a cFS at another address. The network purpose comes first.
- **Possible:** a time source inside cFS. The lockstep is the other half.
- **Not affected:** link security, and cFS in the installers.

## 4. Extension or library

**The link is a Basilisk extension.** The library is not necessary.

| Question | Extension (`bsk-sdk`) | Library with a thread, as `sms_core` |
|---|---|---|
| Does it exist for Basilisk 2.13.0 and Python 3.14? | Yes, built and flown | Yes |
| Does it read the messages of the flight software without Python? | Yes. The trial reads the message in the memory of each port | Only with addresses that Python gives it. A thread can then read a half-written message |
| Python in the step | None from the link. 194.1 functions in a step with it and without it | None, but the message is not tied to a step |
| Can a command enter the run? | Yes, as a Basilisk message | No way without a module |
| Lockstep | Yes | No |
| Tied to one Basilisk version | Yes. The app checks it at load | No |
| Windows | Proven by the ground link with GCC | Proven by `sms_core` |

The extension is a second module in the same package as the ground link. It
needs no new tool.

## 5. Messages, message IDs and sizes

### 5.1 The layout

A message has the cFS header, then the data as they are in the memory of the
processor.

| Octets | Telemetry | Command |
|---|---|---|
| 0 to 5 | The CCSDS primary header, big-endian | The same |
| 6 to 11 | The cFS time: 4 octets of seconds, 2 of 2⁻¹⁶ s | 6: the function code. 7: the checksum. 8 and up: the arguments |
| 12 to 15 | Spare | |
| 16 and up | The data | |

- **The data of a port are the Basilisk message as it is.** Its layout is the
  C structure in the generated header. A cFS app that includes the header
  reads it with no conversion.
- **The byte order is that of the processor.** Both sides are little-endian
  today (x86_64, ARM64). The first housekeeping message of cFS tells if they
  agree. If not, the link refuses to start and says so.
- The checksum is the exclusive or of all octets, from `0xFF`. It is the same
  in both byte orders.
- The link checks each message that arrives: the length, the header flags and
  the checksum. A wrong one is counted, and named in the report.

### 5.2 The message IDs

| ID | Message |
|---|---|
| `0x0A00` | `SMS_HK`: command counter, error counter, heartbeat, mode, enabled, last command |
| `0x0A01` | `SMS_MONITOR`: the signals for LC, as 32-bit numbers |
| `0x0A02` | `SMS_EVENT`: number, kind and text |
| `0x0A03` | `SMS_PARAMETER`: the answer to a parameter dump |
| `0x0A10` and up | One for each port of the flight software |
| `0x1A00` | The commands of the adapter, with function codes |
| `0x1A01` | The request for `SMS_HK` |

- **They are free in the sample mission.** It uses 97 IDs. The first
  processor has `0x0800` to `0x08FF` and `0x1800` to `0x18FF`. The second has
  the same with `9` in place of `8`.
- **The user can change** both bases, and each ID alone. SMS refuses an ID
  that is used twice, and one with the wrong command bit.
- The plan uses version 1 of the cFS message IDs, as the sample mission. A
  mission with the extended header (version 2) has a different header. SMS
  finds this in the first housekeeping message and says so. Its support is
  not in the first version.

### 5.3 The limits of CI_LAB and TO_LAB

| Limit | Measured | What SMS does |
|---|---|---|
| Size of a message | 768 octets with the header arrive. 769 do not, and nothing tells it | A larger port is refused before the run, with its name and size |
| Messages in each read | 11. The 12th waits for the next 10 ms | SMS shows the rate that the schedule entry allows: 1,100 each second |
| Subscriptions of TO_LAB | 50, and the sample mission uses 36 | SMS subscribes to the adapter's commands only. Its own telemetry need not come back |
| Commands with a wrong checksum | CI_LAB sends them to the bus | The adapter refuses them |

In template 07 the largest port has 576 octets.

### 5.4 Is another link faster?

The trial also spoke to SBN, the network app of the bundle.

| Link | Median | 95 % | Largest | cFS needs |
|---|---|---|---|---|
| CI_LAB and TO_LAB, sample tables | 242 ms | 464 ms | 487 ms | Nothing |
| CI_LAB and TO_LAB, one schedule entry | 6.6 ms | 6.9 ms | 7.7 ms | The entry |
| SBN, with its receive task on | 0.21 ms | 187 ms | 187 ms | A peer entry and one flag |

**CI_LAB and TO_LAB come first.** Their delay has a limit, and each ground
tool knows them. SBN is quicker most of the time, but not always. Its protocol
also carries a hash of the cFS version. SBN stays a later option. The message
layer is the same.

## 6. Time and pacing

### 6.1 From the scenario epoch to the cFS time

`cFS seconds = TAI(epoch) - TAI(epoch of the cFS mission) + simulation time`

- The sample mission counts from 1980-01-01 00:00:00 and keeps TAI. With 37
  leap seconds, 2030-01-01 00:00:00 UTC is 1,577,923,237 s.
- A mission can choose another epoch, UTC in place of TAI, and another count
  of leap seconds. All three are fields of the scenario section.
- cFS counts the seconds in 32 bits, so it has no time before its epoch and
  none after 2116. SMS refuses such a scenario with this reason.
- The simulation counts in TDB. The difference to TAI is a periodic term of
  at most 3.4 ms (the ground link's plan, section 5).

### 6.2 The start

1. SMS sends `SET_TIME` with the start of the scenario.
2. It asks for the housekeeping of cFE TIME 8 times, and takes the quickest
   answer. cFS is then 4 to 7 ms late.
3. It sends `ADD_ADJUST` or `SUB_ADJUST` with the difference.
4. The first step starts at the moment when cFS shows the start time.

**The bound:** within 0.2 ms after the correction, for 18 s, on one computer.
Phase 2 measured an hour: within 0.2 ms, but for two jumps of two ticks (20 ms) while the
computer did other heavy work. The OSAL of cFS on Linux counts in ticks.
It loses a tick that comes while another waits: it uses `sigwait` and does
not count the overruns. So the number is 1 ms for a cFS that loses no tick, and the report
tells when it did.

The run repeats the
measurement each 10 s, shows it and records it. It does not correct the time
during a run, because a jump of the time can skip a stored command.

### 6.3 The clock

**`simSynch` replaces `sil/pacing.py` in a run with cFS.** Its default
accuracy is 10 ms, and steps then start up to 10 ms early. The plan sets
0.1 ms. The late steps and the largest lag then come from the link's module,
which has a clock of its own.

| Clock, nothing else runs | Step after its due time, median | 99 % | Largest |
|---|---|---|---|
| `simSynch`, 10 ms (its default) | 2.6 ms too early | | |
| `simSynch`, 0.1 ms | 0.04 ms | 0.21 ms | 0.22 ms |
| The link's own wait | 0.21 ms | 0.29 ms | 0.60 ms |
| `sil/pacing.py` | 0.24 ms | 0.36 ms | 0.60 ms |

**One caution.** `simSynch` uses the system clock on Linux. A correction of
that clock during a run moves the pace. The link's module uses the monotonic
clock, so it sees such a jump and the report names it.

**A run with cFS takes as long as its simulated time.** The Run page, the
command line and the manual say this before the start, with the end time.

## 7. The flight software adapter

### 7.1 What it is

One C file, `adapter.c`, and one table for each scenario. The file has no
data of a scenario. The table has the IDs, the ports, the parameters and the
commands. Python writes the table from the same `FswGraph` as the export.

- **In a run,** the extension has `adapter.c` inside. It gets the table as
  data. No compiler is necessary on the user's computer.
- **In an export,** SMS writes `adapter.c` and the table as C code,
  `generated/cfs_ports.c`. A user can build it into their own program or,
  later, into a cFS app.

The brief says "generated C". Here the logic is fixed C, and only the table
is generated (Q1).

### 7.2 The commands

| Function code | Command | Effect in the run |
|---|---|---|
| 0 | `NOOP` | An event with the version |
| 1 | `RESET_COUNTERS` | The counters of `SMS_HK` are 0 |
| 2 | `RESET` | The reset function of each flight software module, at the next step |
| 3, 4 | `ENABLE`, `DISABLE` | Off: the outputs of the flight software are 0 at the actuators |
| 5 | `SET_PARAMETER` (number, value) | The value in the module, at the next step |
| 6 | `DUMP_PARAMETERS` | One `SMS_PARAMETER` for each parameter |
| 7 | `SET_MODE` (mode, condition) | `ModeSwitch` takes the guidance of this mode |
| 8 | `SET_WHEEL_AVAILABLE` (wheel, 0 or 1) | The availability message of the flight software |
| 9 | `SET_DEVICE_POWER` (device, 0 or 1) | The device message of an instrument, a transmitter or a load |
| 32 and up | Each command that a flight software program declares | Through the SIL contract, version 3 |

- 0 and 1 have the same meaning as in the apps of cFS.
- A refused command raises the error counter and sends an event with the
  reason: unknown code, wrong length, wrong checksum, value out of range.
- `SET_PARAMETER` changes only the parameters that the export lists. A
  parameter that a module reads at its reset only has a mark in the
  dictionary, and needs `RESET` after it. The result of the run records each
  change.

### 7.3 `ModeSwitch`

The mode switch of today, `engine/mode_manager.py`, is Python. **A run with
cFS uses a new C++ module that does the same work.** It passes on the
guidance of the mode in force. It changes the mode by a command, or by the
transitions of the scenario. A test compares it with the Python module, bit
for bit. The Python module stays for the runs without cFS.

### 7.4 The Basilisk modules and the user's own program

| | Basilisk modules of the run | The user's own SIL program |
|---|---|---|
| Ports | The messages of the modules | The messages that the bridge writes, so they are the same ports |
| Commands 2 to 9 | As in the table above | `RESET`, `ENABLE`, `DISABLE` and the devices. Parameters and modes only if the program declares them |
| Commands of the program | None | From 32, in the order of its declaration |
| Way into the program | None | The bridge of today, with the lines of decision GL-11 |

The adapter and the program stay separate. The program needs no change and
no link to cFS. The bridge is Python today. So the plan moves it to C++
before it promises this case (Q3, section 13).

## 8. The cFS configuration that SMS writes

SMS writes files into a folder that the user chooses. It never builds cFS and
never writes into a cFS tree on its own.

| File | What it is |
|---|---|
| `tables/sch_lab_entry.txt` | The one schedule entry and the new rates, with the place to add them |
| `tables/sc_ats1.c`, `sc_rts001.c` and up | The command schedule, and the sequence of each mode change |
| `tables/lc_def_wdt.c`, `lc_def_adt.c` | The watchpoints and the actionpoints |
| `inc/sms_msgids.h`, `inc/sms_msgs.h` | The message IDs and the C structures |
| `sms_cfs.xtce.xml` | The messages in the cFS layout, for a ground tool |
| `commands.csv` | The command dictionary: name, message ID, function code, arguments, units, range |
| `SOURCES.md` | Each entry with the scenario field that made it |
| `README.txt` | The build steps, in order |

- **Tables are C source files,** the form that a cFS mission uses. Each entry
  has a comment with its scenario field. The build of cFS checks them.
- **TO_LAB needs no table.** SMS sends the subscriptions as commands, and
  lists each one with its result.
- The trial loaded generated tables of all four kinds into cFS.

### 8.1 A plan as an absolute time sequence

Each request of the command schedule (`operations/exports.py`) becomes one
entry, with the identifier of its activity.

| Request | Adapter command |
|---|---|
| `SET_POINTING` | `SET_MODE`, if the scenario has this mode |
| `INSTRUMENT_ON`, `_OFF`, `TRANSMITTER_ON`, `_OFF`, `LOAD_ON`, `_OFF` | `SET_DEVICE_POWER` |
| `MANEUVER` | Not in the first version. SMS lists it as left out, with the reason |

- A time tag has whole seconds. SMS rounds up, and lists the difference.
- **SC acts once each second,** at a phase of its own. In the trial the
  commands for 12 s and 15 s left at 12.3 s and 15.3 s.
- SC does not load a sequence at its start. SMS lists the four commands that
  load, check, activate and start it, and sends them when the user clicks.
- A sequence has 1000 commands at most. SMS uses the second one for the rest,
  and refuses a longer plan.

### 8.2 A mode change as a limit

| Mode change of the scenario | cFS |
|---|---|
| Signal, test and value | A watchpoint on the signal in `SMS_MONITOR` |
| `from_mode` | A second watchpoint on the mode. The actionpoint takes both |
| `hold_s` | The count of the actionpoint: `hold_s` divided by the sample time, plus 1 |
| `to_mode` | A relative sequence: `SET_MODE`, then the command that arms the actionpoint again |
| The order of the list | `SET_MODE` carries the mode that it starts from. The adapter refuses it when another change was first |

- **The count follows the simulation,** not a clock. SMS sends `SMS_MONITOR`,
  then at once the sample command of LC.
- LC compares 32-bit numbers. SMS shows the rounded limit when it differs.
- The sample mission has 4 relative sequences, so 4 mode changes. SMS refuses
  more, and names the setting of cFS that gives more.
- **LC decides in the same sample as the app. The command comes up to 1 s
  later,** because SC starts a sequence at its next wakeup. The trial
  measured 0.5 s in a run. Section 7 of the brief asks for one sample (Q2).

## 9. The scenario section

A spacecraft gets an optional block `cfs`. The next free schema step brings
it (the ground link takes 46). The migration sets the version only, so each
older file opens and gives the same results.

```json
"cfs": {
  "interval_s": 1.0,
  "telemetry_base": "0x0A00",
  "command_base": "0x1A00",
  "mission": {"epoch": "1980-01-01T00:00:00", "time_scale": "TAI", "leap_seconds": 37},
  "messages": [{"message": "attGuidance", "id": "0x0A13", "interval_s": 0.1}],
  "limits": {"sample_s": 1.0, "decided_by": "cfs"}
}
```

| Field | Meaning |
|---|---|
| `interval_s` | Simulated time between two messages of a port. Default 1 s |
| `telemetry_base`, `command_base` | The first message IDs, as text in the form of cFS |
| `mission` | The time settings of the user's cFS (section 6.1) |
| `messages` | Only the ports that differ: another ID, another interval, or off |
| `limits.sample_s` | The time between two samples of LC |
| `limits.decided_by` | `app` (default) or `cfs`: who decides the mode changes |

**The switch, the address and the ports are not in the file.** They belong to
the run (GL-8). A file from another person never opens a port and never
commands a cFS. With `decided_by` = `cfs` and no cFS connected, the run does
not start, because it would have no mode changes.

## 10. cFS in the window, the command line and the API

### 10.1 What the ground tools of the bundle do

| Seen in | Taken | Left |
|---|---|---|
| cFS-GroundSystem | The step "enable telemetry first". One page for each app. Command with its name, ID and function code together | Hex dumps as the main view. A dialog for each app. Finding cFS by its address with no word about it |
| The COSMOS plugin | One screen for each app: command counter, error counter, version. For each packet its time, its arrival time and its count | The free choice of colours. A script to do each set-up step |

No text, picture or code of either tool is used.

### 10.2 Where it is

| Place | What |
|---|---|
| **Scenario**, the spacecraft, a new page **cFS** | The section of 9, the list of messages with their IDs, the limits as a table |
| **Run**, a section **cFS** | On or off, address, ports. **Test the connection**, **Write files...**, **Open folder** |
| **Run**, while a run goes on: a panel **cFS** | Tabs **Status**, **Messages**, **Commands**, **Events**, **Tables** |
| **Results › cFS** | The same tabs after the run, the record, **Repeat without cFS** |
| **Timeline** | A row for the events of cFS, and one for the commands |

### 10.3 The section on the Run page

```
NASA cFS                                               [ On  o ]
  Address  [ 127.0.0.1 ]   Command port [ 1234 ]   Telemetry port [ 2234 ]
  Copy of all messages to port [ 2235 ]            This computer only
  [ Test the connection ]   Connected: cFE 7.0.2, 14 apps, answer in 5.2 ms
  A run with cFS takes as long as its simulated time: 1 h 12 min, until 17:40 UTC.

  Files for cFS   [ Write files... ]  [ Open folder ]
      Written 2026-12-29T16:02:00Z. They fit this scenario.
  How to: Connect SMS to cFS
```

### 10.4 The panel during a run

```
cFS   (o) Connected   127.0.0.1:1234   cFE 7.0.2   |  Scenario 2030-01-01T00:12:31.4Z   cFS +0.05 ms
  Status | Messages | Commands | Events | Tables

  Commands                                                          [ Send a command... ]
  Run time   Command             To                    Arguments      Result
  start      Set the time        cFE TIME 0x1805:7     1,577,923,237  Done
  start      Subscribe           TO_LAB   0x1880:2     0x1A00         Done
  751.0 s    SET_MODE            Adapter  0x1A00:7     safe           Accepted, from cFS (SC)
  751.0 s    ARM ACTIONPOINT     LC       0x18A4:3     0, active      No answer in 5 s
  ---------------------------------------------------------------
  0x1A00 07  "SET_MODE"   18 00 C0 00 ...                             [ Copy ]
```

- **Status:** the link state with an icon and a word, and the version. Below
  it are the apps with their counters, the two times and the round trip.
- **Messages:** ID, name, rate, last time. A click shows the decoded fields
  as a value sheet with units.
- **Commands:** what SMS sent, with the bytes, and what came from cFS. The
  result comes from the command counter and the events of the app. The user
  picks a command from a list with names. SMS shows its bytes before it goes.
- **Events:** time, app, kind, text. A filter for each app.
- **Tables:** the entries that SMS wrote, each with a link to its scenario
  field. SMS cannot read the values that cFS uses. The table registry of cFS
  gives the file that it loaded last, and the time.
- **Link states:** Not connected, Connected, No answer. The link asks for a
  housekeeping message each second. No message for 3 s gives "No answer".
- The panel reads copies four times each second. The run never waits for it.

### 10.5 The errors

| Cause | Text |
|---|---|
| No cFS at the start | cFS does not answer at 127.0.0.1, port 1234. Start `core-cpu1`, then test the connection. |
| cFS runs, no telemetry | cFS runs but sends nothing. Another tool may have taken its telemetry: TO_LAB sends to one address only. |
| The port is in use | Port 2234 is in use by another program, for example a ground tool. Close it, or give it the copy at port 2235. |
| cFS is slow | cFS answers in 240 ms. Its schedule table has no entry for each tick. **How to add it** |
| Another layout | Message 0x0805 has 64 octets, expected 56. This cFS has other headers. |
| The time differs | The cFS time is 1.2 s from the scenario time. Stored commands run at the wrong time. |
| cFS stops | No message from cFS since 751 s. The run goes on. |

### 10.6 The command line and the API

| Function | Command line | Python API |
|---|---|---|
| Write the files | `cfs files SCENARIO --out FOLDER` | `api.cfs_files(...)` |
| List messages, commands and limits | `cfs describe SCENARIO` | `api.cfs_description(...)` |
| Test the connection | `cfs status [--address A]` | `api.cfs_status(...)` |
| Send one command | `cfs send NAME [ARGUMENTS]` | `api.cfs_send(...)` |
| Run with cFS | `run` and `sil`: `--cfs 127.0.0.1:1234:2234` | `cfs=CfsLink(...)` |
| Repeat a run without cFS | `run --repeat-commands FILE` | `CfsLink(repeat=...)` |
| Counters, commands, events, times | In the report of the run | `result.cfs` |

### 10.7 The first-time path

The how-to is "Connect SMS to cFS". Its steps:

1. Get cFS at the pinned commit. Add the one entry. Build and start it.
2. Open the new template. Test the connection. Start the run.
3. Read one message. Send one command.

**How it is tested:**

1. A CI job runs the commands of the page, copied from the page by the test.
   The ground link has this pattern (`cpp/tests/test_how_to.py`).
2. A person does the page once from a clean checkout. The steps and the time
   go into the trial's README.
3. A person who knows SMS and not cFS does it once (Q7).

### 10.8 Words for the glossary

Software Bus, message ID, function code, SC, LC, HK, DS, CI_LAB, TO_LAB,
absolute time sequence, relative time sequence, watchpoint, actionpoint,
housekeeping, table, spacecraft time. Each has one line, also as a tooltip.

## 11. Record and replay

The run writes two files, line by line:

- `cfs_commands.txt`: each command that acted, with its step in whole
  nanoseconds, in the form of the ground link's record;
- `cfs_messages.txt`: each message in both directions, with the simulation
  time, the monotonic time, the ID and the octets.

| A replay can | A replay cannot |
|---|---|
| Give the same results, bit for bit, without cFS | Show what cFS would do in a changed scenario |
| Run faster than real time | Give the timing again. The report keeps the timing of the first run |
| Show the messages, events and times of cFS on the pages | Take new commands |
| Continue after the end of the record, without commands | Prove that cFS would send the same commands again |

The replay checks the hash of the scenario and of the message table. If a
port changed, it refuses. If only a value changed, it runs and says: "cFS did
not see this change." The ground link proved the exact replay with 20 runs and
240 commands. The cFS link uses the same code.

**What M6 built in another way**
(`changes/decisions/2026-12-29-cfs-record.md`, CFS-64 to CFS-68):

- The replay reads `cfs_messages.txt`, not the commands. So the same code
  acts on the same octets, and the events and the clock are there again.
- `cfs_commands.txt` also has the refused commands with their reasons.

## 12. Network, build and licences

### 12.1 This computer

The link opens 127.0.0.1 only, and the address is not an input of the C++
part. **cFS itself listens on each network of the computer,** and CI_LAB has
no password. Anybody on the network can command that cFS. The how-to says
this first, and gives a firewall line. SMS never opens a port to the outside.

### 12.2 Another computer (design only, not built)

The purpose is the one that the ground link plans, with a second user:

- One host that the user types as a number. No default. Offline mode refuses
  it. `network.permit_external(address, ports)` checks the policy, writes the
  line to `network.log`, and returns a permission object.
- The C++ transport takes another address only with this object. It then takes
  datagrams from this address only, counts the others and names them.
- **Tests:** without the object, the C++ part refuses `192.0.2.1` before it
  makes a socket. With the object and offline mode, it refuses too. A test
  reads the source: only `cpp/link/transport.*` has a socket call.

The trial spoke to a cFS in a network of its own on the same computer, with
another address. All 200 messages came back, in 9.8 ms (median). The time
bound on a real network is not known. Recommendation: later (Q6).

### 12.3 Windows

cFS has no Windows version. A user can run it in WSL 2, the Linux of Windows.

- In the default mode, WSL has another address than Windows. For the link this
  is another computer, so it needs section 12.2.
- In the mode "mirrored", both sides use 127.0.0.1.
  [Microsoft's page](https://learn.microsoft.com/en-us/windows/wsl/networking)
  does not name UDP. A
  [user's report](https://nl.mathworks.com/matlabcentral/answers/2180822-simulink-on-windows-11-cannot-talk-to-wsl2-app-over-udp-sockets)
  says that large UDP datagrams do not arrive there. **This was not tested**
  (Q5).

### 12.4 The build

- One more module in the extension package of the ground link, in the same
  build: GCC on Linux and MSYS2 GCC on Windows, glibc 2.34.
- `bsk-sdk` 2.13.0 is the build tool that decision GL-12 allows.
- Where the extension is missing, the app says "This install has no cFS link"
  and all else works.
- **CI:** a Linux job clones `nasa/cFS` at `015aaa3`, adds the entry, builds
  it and runs the tests of section 14. The build took 55 s in the trial. The
  job keeps the built cFS in its cache.

### 12.5 Licences, from the licence texts

| Item | Use | Licence |
|---|---|---|
| cFS bundle, with CI_LAB, TO_LAB, SC, LC, SBN | CI test, cloned | Apache 2.0: `LICENSE` in the bundle and in each app |
| The COSMOS plugin and cFS-GroundSystem of the bundle | Read only | Apache 2.0: their `LICENSE` files |
| `bsk-sdk` 2.13.0 | Build | ISC: the text in the package |
| OpenC3 COSMOS | None | "OpenC3 Builder's License", not open source. No CI job uses it |

**The generated files copy no cFS code.** They name the types, macros and
message IDs of cFS, and fill them with numbers of the scenario. The trial's
folder has no cFS file: its script changes the schedule table in the user's
clone. The change to that table stays a short text with instructions, because
the full file is NASA's.

## 13. The existing time-critical Python paths

### 13.1 The measurements

A step of template 07 at 0.1 s, on a computer with nothing else to do.
"Outside the program" is the share of the step that is not the flight software
or the firmware.

| Path | Median | 99 % | Largest | Outside the program |
|---|---|---|---|---|
| The program's own step | 0.005 ms | 0.010 ms | 0.05 ms | |
| `sil/session.py`, `contract.py`, `transport.py`: round trip | 0.48 ms | 1.36 ms | 3.3 ms | 99.0 % |
| `sil/bridge.py`: the whole step | 0.84 ms | 1.78 ms | 3.7 ms | 99.4 % |
| The same, with `sil/telemetry_link.py` and `fsw_export/packets.py` | 0.97 ms | 2.46 ms | 3.5 ms | 99.4 % |
| For comparison: the same octets over pipes, in C++ | 0.09 ms | 0.30 ms | 0.8 ms | |
| `fil/device_bridge.py`: one wheel | 0.30 ms | 0.75 ms | 3.3 ms | 99.9 % |
| `fil/closed_loop.py`: a step of four wheels | 1.79 ms | 3.22 ms | 6.1 ms | 99.9 % |

| Pace, a step of 0.1 s | Nothing else computes: median, largest | Beside a Python thread that computes |
|---|---|---|
| `sil/pacing.py`, `Pacer.wait` alone | 0.23 ms, 0.34 ms | 5.4 ms, 7.3 ms |
| `engine/live_view.py`, `LiveFeed.pace` alone | 0.23 ms, 0.33 ms | 5.4 ms, 6.1 ms |
| `Pacer.wait` in a run | 0.24 ms, 0.60 ms | 758 ms, 1438 ms |

- **The timing that a report shows is mostly Python.** A round trip of
  0.48 ms has 0.005 ms of flight software in it.
- **The four step loops of `fil/`** (`bench.py`, `mtb_bench.py`,
  `sensor_bench.py`, `thr_bench.py`) use `device_bridge.py` in the same way.
  They were read, not measured alone.
- `sil/commands.py` acts only in a step with a command.

### 13.2 The app's models

About 50 Python classes of the app run as Basilisk modules, in simulated time
only. NP-2 says that they are not time-critical, and their results do not
depend on a clock. But a run at real time waits for them:

| Model in template 07 | Median in a step |
|---|---|
| `GeodeticProxy` | 0.08 ms |
| `MidStepPlanetOrientation`, three times | 0.07 ms each |
| `MidStepState` | 0.14 ms |

Together this is about 0.4 ms of each step. In a process of its own the step
still starts on time. Basilisk 2.13.0 makes two of these workarounds
unnecessary (backlog, B213-6), and that work would shorten the list. Q4 asks
how to read the rule here.

**A caution for tests.** Basilisk steps in a thread of its own. The profiler of
Python (`sys.setprofile`) does not see that thread. The trial of the ground
link used it to count "50 Python calls", and that number is too low. The
conclusion holds: `sys.monitoring` sees all threads, and it counts the same
194.1 functions in a step with the cFS link and without it. The tests of both
links must use `sys.monitoring`.

### 13.3 The proposal

| Step | Moves | To | Results stay the same by | Size |
|---|---|---|---|---|
| A | The exchange: `session.py` (step part), `contract.py` (frames), `transport.py`, `bridge.py`, `commands.py` | A C++ module `SilExchange` in the extension, with pipes, Unix sockets and TCP | The messages of today as test data. The residuals of the SIL tests, bit for bit | L |
| B | `pacing.py`, `telemetry_link.py` | `simSynch` with its factor. The port packets of the ground link (pull request 644 has them) | The same packets, octet for octet | S |
| C | `device_bridge.py`, `closed_loop.py`, the four benches | `SilExchange` for the exchange. The step loop in C++, with the plants of `fil/plants/` | The recorded series of the bench cases | L |
| D | `LiveFeed.pace` and `LiveProbe` | A small C++ module that keeps the pace, takes a new factor during a run, and copies the samples | The samples of the 3D view | M |

- Each step has its own pull requests, with the timing before and after.
- The rows "in doubt" of NP-2 (`trace.py`, `faults.py`, `report.py`) work on
  copies after the exchange. Step A gives them the data after the step, from a
  queue, so they stay Python.
- `fsw_export/templates/sms_sil.py` stays Python. It is the starter for flight
  software that the user writes in Python.
- Until then the four paths stay as they are.

**Steps A and B are built** (milestone M4, decisions CFS-45 to CFS-53). The
exchange, the faults, the comparison, the traces and the pace are in one C++
module, `cpp/sil`. The results, the reports, the traces and the packets are
the same, bit for bit. Without the C++ part, the exchange in Python does the
work. The table has 5,000 steps of template 07 (300 beside a thread). The
own step of the program, in C, takes 0.004 ms:

| A round trip: median, 99 % | In Python | In C++ |
|---|---|---|
| Unix socket | 0.18 ms, 0.35 ms | 0.14 ms, 0.33 ms |
| Pipes | 0.40 ms, 0.71 ms | 0.11 ms, 0.27 ms |
| Unix socket, beside a Python thread that computes | 15.9 ms, 31.4 ms | 0.31 ms, 0.53 ms |
| Pipes, beside a Python thread that computes | 16.3 ms, 27.6 ms | 0.25 ms, 0.56 ms |

**The pace beside a Python thread stays a limit.** In a run of 20 s at real
time, the largest delay went from 6.0 s to 1.7 s. The rest comes from the
app's own Python models (13.2), which wait for that thread. In the window,
only a run with cFS has a process of its own (CFS-36).

**Step C is built** (part of milestone M8, decision CFS-80, with the timing
before and after). The plants of the power bus, the heaters and the data store
stay in Python.

**Step D is built** (part of milestone M8, decision CFS-79, with the timing
before and after).

### 13.4 The check

A new test, `tests/test_no_python_in_timed_paths.py`, in the manner of
`tests/test_import_layers.py`:

1. **By a script, on the source.** Outside the window, only the modules of a
   list may use `time.sleep`, `time.perf_counter`, `time.monotonic`, `socket`
   or `select`. Today 20 modules do. Each entry has a reason: "NP-2, moves in
   step A", or "a duration that a report shows". The list can only shrink. A
   new entry needs a decision.
2. **By a script, in a run.** `sys.monitoring` counts the Python functions in
   a step. With the cFS link, the ground link or the pace, the count must
   equal the count without it.
3. **By review.** No script can tell if a new feature depends on the moment
   when its code runs. The pull request template gets one question on this.

## 14. Test plan and the first measured numbers

"Measured" is from the trial. The tolerance is what Phase 2 must meet, on one
computer with nothing else to do.

| Requirement (brief section 7) | Test in Phase 2 | Measured | Tolerance |
|---|---|---|---|
| No effect without cFS | The golden files of all templates | Not touched | Identical octets |
| The link does not change the run | Templates with flight software, with and without cFS | 0 of 45 series, template 07 | Identical bits |
| Message fidelity | Each port comes back from cFS | 301 of 301, 0 different octets | 0 different |
| The XTCE file | A second reader reads each field | Not in the trial | 0 different |
| Commands | CI_LAB, then the adapter, then a mode change | A wheel switched off through SC | Counter, event and Timeline agree |
| Time after the start | The difference over an hour | Within 0.2 ms in 18 s. In an hour the same, but for two jumps of 20 ms on a busy computer | 1 ms, when cFS loses no tick |
| Send time | Step after its due time, in its own process | 0.17 ms median, 0.83 ms largest | 1 ms for 99 % |
| Round trip | One schedule entry | 9.78 ms median, 11.6 ms largest | 15 ms for 99 % |
| Time of the link in a step | 6 messages | 0.06 ms median, 0.08 ms for 99 % | 0.1 ms median |
| No Python in the step path | `sys.monitoring`, with and without the link | 194.1 and 194.1 functions | The same count |
| Lockstep | Unpaced run, each step waits | 601 of 601 answers, 100 steps each second | No answer lost |
| Stored commands | A short plan as a sequence | Commands for 12 s and 15 s at 12.3 s and 15.3 s | Less than 1.1 s late (Q2) |
| Limits | A mode change by LC and by the app | LC in the same sample, the command 0.5 s later | The sample equal, the command less than 1.1 s later (Q2) |
| cFS stops in the run | Kill it at 4 s | 0 series differ, the run went on | The same |
| No cFS at the start | - | 0 series differ, 5 s wait, clear text | The same |
| The port is in use | - | "cannot use the port 2234 ...: Address already in use" | A clear text |
| A wrong layout | Three bad messages | All three refused and counted | The same |
| Network | Section 12.2 | Not built | Refused |
| Platforms | Linux with cFS, Windows with a stand-in for cFS | Linux only | Both |
| First-time path | Section 10.7 | Not in the trial | Steps and time recorded |
| Moved Python paths | Section 13.3 | The table of 13.1 | The same results, and quicker |

The stand-in for cFS is a test program that speaks the protocol. It tests the
link on Windows. It never replaces the test with the real cFS.

## 15. Milestones

The order of the brief, with two changes. **The SIL exchange moves to C++
before the stored commands,** because the user's own program needs it for a
clean link to cFS. **M1 needed pull request 644 in `develop`,**
because it uses its transport. All milestones go into the branch
`feature/cfs`. One last pull request brings it into `develop`.

| Milestone | Scope | Pull requests | Acceptance | Size |
|---|---|---|---|---|
| M1 Link, adapter and time | The message layer, the additions to the transport, the adapter, `ModeSwitch`, the clock, the own process. Command line and API. The check of 13.4. The CI job with cFS | 3 | The rows of section 14 for the link, the time, the robustness and Python | L |
| M2 Configuration | The section and its migration, the ID plan, all files of section 8 without SC and LC, the template | 2 | Each file builds in cFS. XTCE row | M |
| M3 cFS in the window | Section 10, the how-to, the glossary | 3 | GUI tests, pictures in both themes, 10.7 step 1 | L |
| M4 SIL in C++ | Steps A and B of 13.3. The user's own program with cFS | 2 | The same residuals. The timing before and after | L |
| M5 Stored commands and limits | Section 8.1 and 8.2, the comparison with the app's mode changes. Entries for HK and DS | 2 | The rows for SC and LC | M |
| M6 Record and replay | Section 11 | 1 | Identical bits in 20 runs | S |
| M7 Packaging and records | Installers, notices, manual, model page, compliance documents, "no direct link". The network purpose, if Q6 says yes | 2 | A release dry run, 10.7 steps 2 and 3 | M |
| M8 The other Python paths | Steps C and D of 13.3 | 3 | The same results. The timing before and after | L |

Sizes, with tests: S is under 1,000 lines, M is about 1,500, L is 2,000 to
3,000. M8 does not depend on cFS. It can go after the release.

## 16. Risks

| Risk | Effect | Treatment |
|---|---|---|
| The user does not add the schedule entry | Slow, but correct | **Test the connection** measures the delay and shows the entry |
| A mission changed the headers, the IDs or the time | Wrong values | The first housekeeping message shows it. The link refuses to start |
| The run is late | Late steps, wrong timing | The own process. Late steps are counted and shown. The run never skips a step |
| `engine_host.py` in the installers | It was made for a window that is not in use yet | M1 tests it in both installers first |
| A new version of cFS | The tables or the headers change | The commit is pinned. An update is a pull request of its own. SMS shows the version that it was tested with |
| The user expects a run faster than real time | A long wait | The Run page shows the end time first. The replay is the quick way |
| CI_LAB takes commands from anybody | A stranger commands the user's cFS | Section 12.1. SMS says it before the first connection |
| The clock of the computer is corrected during a run | A jump of the pace | The monotonic clock of the link sees it, and the report names it |
| Two runs use one cFS | Mixed messages | The port is in use for the second run. Clear text |

## 17. Questions for the owner

**Answered on 2026-12-29: "Approve with all recommendations".** Thus the right
column is the decision (CFS-11 to CFS-19).

| # | Question | Recommendation |
|---|---|---|
| Q1 | The adapter: may its logic be one fixed C file, with a generated table (7.1)? The brief says "generated C". Fully generated C needs a compiler on each user's computer | **Yes.** The same file then serves the run and the export |
| Q2 | LC decides in the same sample as the app, but SC sends the command up to 1 s later (8.2). May the tolerance be: the same sample for the decision, less than 1.1 s for the command? | **Yes.** cFS works like this. A faster SC changes the meaning of its times |
| Q3 | May the SIL exchange move to C++ as M4, before the stored commands (13.3, steps A and B)? Until then a user's own program has no cFS link | **Yes.** Otherwise a link to a program on its own clock runs through Python |
| Q4 | The app's own Python models run in each step, also at real time (13.2). Does the rule cover them? | **No, as NP-2 says,** with the run in its own process. Move them only if a run at real time gets late |
| Q5 | Windows with cFS in WSL: promise it, or say "not tested"? | **Say "not tested"** in the first version. A person with Windows tries it once, before the release |
| Q6 | Build the network purpose for a cFS on another computer (12.2)? | **Not in the first version.** The design keeps it cheap. The answer can be the same as for the ground link |
| Q7 | Will you, or a person who does not know cFS, do the how-to once (10.7)? | **Yes, once, before the release** |
| Q8 | The proposal for `fil/` and the live view (13.3, steps C and D): approve it as M8? | **Yes, after the release** with cFS |
| Q9 | A new block `cfs` in the scenario file, one schema step, with the switch and the address outside (9)? | **Yes** |

## 18. Decisions taken without asking

They follow the brief or the simplest way. The record is
`changes/decisions/2026-12-29-cfs-phase-1.md`.

- **CFS-1:** The link is a Basilisk extension.
- **CFS-2:** CI_LAB and TO_LAB carry the messages. SBN stays an option.
- **CFS-3:** The message IDs start at `0x0A00` and `0x1A00`.
- **CFS-4:** The data of a port are the Basilisk message as it is.
- **CFS-5:** The time gets one correction after `SET_TIME`, and none during
  the run.
- **CFS-6:** `simSynch` works with an accuracy of 0.1 ms.
- **CFS-7:** A run with cFS has its own process.
- **CFS-8:** SMS sends the sample command of LC, after each monitor message.
- **CFS-9:** The switch, the address and the ports belong to the run.
- **CFS-10:** SMS writes table source files, and no compiled tables.

**What M1 built in another way** (`changes/decisions/2026-12-29-cfs-link.md`,
CFS-20 to CFS-28):

- The link is in the extension of the ground link, not in one of its own
  (sections 3.1 and 4).
- The message layer is C99, so that an export can use it too.
- The app waits for the 1 Hz signal of cFS before it sets the time (section
  6.2).
- A port that is too large stays out of the bus. It does not stop the run
  (section 5.3).

**What M5 built in another way**
(`changes/decisions/2026-12-29-cfs-stored-commands.md`, CFS-55 to CFS-63):

- The run starts 0.05 s before the wake-up of SC, so SC has no phase of its own
  any more (section 8.1). A command came 0.1 s after its time, not up to 1 s.
- A sequence holds 800 commands, not 1000: the buffer of SC is full before
  (section 8.1).
- The loads of a plan get no command. They belong to an activity, not to a
  device (section 8.1).
- A change from any mode needs one relative sequence for each mode that it
  can start from (section 8.2).
- The second table of a long plan has the name of an example of the sample
  mission, `sc_ats2_test`, because its build already has this file.

**Authorisations of the brief's section 4.** Phase 1 used one: `bsk-sdk` as a
build tool, in the trial only. It cloned cFS to a temporary folder.

## 19. What was not verified

- **Windows.** The message layer compiles there. The link did not run. The
  ground link shows that the build works.
- **WSL.** No computer with Windows was available.
- **Two real computers.** The trial used two addresses on one computer, with
  no delay and no loss.
- **The time over a long run.** The longest measurement took 18 s.
- **A mission with other headers,** the extended message IDs or another epoch.
- **`simSynch` on Windows,** and its behaviour when the system clock jumps.
- **A user's own SIL program** with cFS, and more than one spacecraft.
- **HK and DS** with messages of SMS. LC, SC, TIME, EVS, CI_LAB and TO_LAB
  were used.
- **The XTCE file** in the cFS layout. The trial compared octets.
- **`SET_PARAMETER`, `RESET`, `ENABLE`, `DISABLE` and `SET_MODE`** are design
  only. The trial used the wheel command.
- **The pages.** Nothing was built for them. The texts of section 10 are
  proposals.
- **cFS as a normal user** outside a container. The trial ran it as root.
