# A neutral ground link: design and milestone plan

This is the Phase 1 design for the brief
[`GROUND_LINK_BRIEF.md`](GROUND_LINK_BRIEF.md) (owner, 2026-12-27). It
follows the pattern of the NEPTUNE plan
([`../neptune/NEPTUNE_PLAN.md`](../neptune/NEPTUNE_PLAN.md)). The
measurements are in the
[trial](../developer/ground-link-trial/README.md). Phase 1 adds no
production code, no schema change and no dependency.

**Status: approved by the owner in writing on 2026-12-29, with the
recommendation of each question in section 14, and built.** Phase 2
followed the milestones of section 12. The text below is the plan as it
was approved. [The ground link](../models/ground-link.md) describes what
the app does.

**Contents**

0. [Summary for the gate](#0-summary-for-the-gate)
1. [What was read, built and measured](#1-what-was-read-built-and-measured)
2. [The brief's facts, checked](#2-the-briefs-facts-checked)
3. [Architecture](#3-architecture)
4. [The description of packets and commands](#4-the-description-of-packets-and-commands)
5. [The time layout](#5-the-time-layout)
6. [The telemetry link](#6-the-telemetry-link)
7. [The command link and exact replay](#7-the-command-link-and-exact-replay)
8. [The writers](#8-the-writers)
9. [The link in the window, the command line and the API](#9-the-link-in-the-window-the-command-line-and-the-api)
10. [Network, build and licences](#10-network-build-and-licences)
11. [Test plan and the first measured numbers](#11-test-plan-and-the-first-measured-numbers)
12. [Milestones](#12-milestones)
13. [Risks](#13-risks)
14. [Questions for the owner](#14-questions-for-the-owner)
15. [Decisions taken without asking](#15-decisions-taken-without-asking)
16. [What was not verified](#16-what-was-not-verified)

## 0. Summary for the gate

**Recommendation: build it.** The trial has every part of the link working
end to end, and no decision of the brief's section 3 had to give way.

- **Neutral.** The link is CCSDS space packets and one XTCE 1.2 file. Yamcs,
  AIT and `space_packet_parser` read the same packets with 0 wrong values.
- **C++ only.** Two small Basilisk modules do the work of a step. The trial
  counted no Python call from the link in a run.
- **No effect on the results.** 0 of 45 series change when the link sends 7
  packets in each of 4321 steps.
- **Commands with exact replay.** 20 runs took 240 commands at random
  moments. Each replay gave the same run, bit for bit.
- **TCP lost no packet** at 900 times real time. UDP lost 2.2 % there, and
  the sender cannot see it. Thus the plan makes TCP the default.
- **The time needs no setup.** A CCSDS time code (CUC, 4 + 3 octets) gives a
  tool the absolute time without the scenario epoch in its configuration.

**Three questions change the plan** (section 14):

- how a command reaches a flight software program while the Python bridge
  exists (Q1);
- `bsk-sdk` as a build tool (Q2);
- live events (Q3).

## 1. What was read, built and measured

- **The code of the app,** on `develop` at `06902e30` (version 2.35.0, schema
  44, Basilisk 2.13.0). This is `fsw_export/`, `sil/`, `network.py`,
  `plugins.py`, `engine_host.py`, `cpp/`, and the run, long-run and event
  modules of `engine/`.
- **The decisions** TLM-1 to TLM-7, FSX-5, SP-1 to SP-5, CPP-1 to CPP-12, NP-1
  and NP-2.
- **The source of Yamcs 5.14.3 and of AIT-Core 3.1.2,** for their behaviour. No line of it is in the repository.
- **Built:** the C++ extension, the description, the Yamcs configuration,
  the AIT files and the measurements of the trial.
- **Measured:** the numbers of section 11.

## 2. The brief's facts, checked

| Fact of the brief | Found |
|---|---|
| Version 2.34.0, commit `795bbc3` | Now 2.35.0 with Basilisk 2.13.0. The files that the brief names are still there and do the same |
| One packet for each port, 64-bit nanoseconds, a written flag | Correct |
| The XTCE file has telemetry only | Correct. It is valid against the XTCE 1.2 schema |
| 36 parameters and 4 containers, from a hand-made capture | A real export of template 07 gives 152 parameters and 7 containers |
| All 180 UDP packets arrived | Not in general. UDP loses packets at full speed (section 6.2) |
| `timeIncludesLeapSeconds: false` | 1 s wrong after a leap second. `true` is correct |
| `seqCountOffset: -1` | It loses packets: two packets of one type in the same millisecond overwrite each other. Use 0 |
| The parameter history of Yamcs returned no rows | The request needs `stop`, because the scenario is in the future |
| The Yamcs time API failed | It is `POST /api/instances/{instance}:setTime`. The link does not need it |
| A second run writes over the first in the archive | Correct, and an instance for each run solves it |
| AIT has no XTCE | Correct. Its telemetry works with generated files, its commands do not (section 8.4) |
| `network.py` does not see native sockets | Correct |
| `engine/events.py` gives the events of a run | Only after the run, from the recorded series. A live event needs its own source (section 4.4) |

### 2.1 Where current rules differ from the brief

The current rules win. The start prompt asks to name each difference.

| Topic | Brief | Current rule, and what the plan does |
|---|---|---|
| Rule on Python | "Add it if it is not in `CLAUDE.md`" | It is there (NP-1, pull request 636). The plan refers to it |
| Decisions | A decisions file for the feature | Each pull request adds files in `changes/decisions/`. The release collects them |
| Compliance listings | Through their generators | Pull requests do not commit the three listings (REC-4) |
| Pages in the window | The design rules of `CLAUDE.md` | The forms of a scenario exist in C++ and in Python, so a new form is written in both. The run and results pages are Python today, so the new panels are Python there |
| Windows build | "Builds in CI" | GCC of MSYS2 (UCRT64) only, no Microsoft compiler or runtime (CPP-5) |
| Dependencies | None new in the app | The same. Section 10.2 has the one build tool |
| The app in the installers | The link is in the installers | The Linux package runs with glibc 2.34 or later. The link must keep to that |

## 3. Architecture

```
 Python, before the run                 C++, in the run
 ----------------------                 ------------------------------------------
 scenario ---> description ---+-------> tables: packets, commands, ranges
                              |
                              |    step:  GroundCommands   first in the flight software
                              |             take, check, record, act, answer
                              |           flight software, models (Basilisk)
                              |           GroundTelemetry  last in the step
                              |             make the packets that are due, send them
                              |                 ^
                              |                 |  receive thread
                              |           Transport: UDP, or one TCP connection
                              |
                              +-------> XTCE file, and the files of a writer
```

### 3.1 The parts

| Part | Where | Language |
|---|---|---|
| The description: packets, commands, limits, version | `spacemissionstudio/ground_link/description.py` | Python, before the run |
| The XTCE file | `spacemissionstudio/ground_link/xtce.py` | Python, before the run |
| Packet layer: headers, numbers, time code, command check | `cpp/link/packet.hpp` | C++20, no Basilisk, no socket |
| Transport: UDP, TCP, the receive thread, the address policy | `cpp/link/transport.*` | C++20, sockets of Linux and Windows |
| The two Basilisk modules | `cpp/ground_link/` | C++ and SWIG, with `bsk-sdk` |
| The connection of the modules to a run | `spacemissionstudio/ground_link/attach.py` | Python, before the run |
| The writers | `spacemissionstudio/ground_link/writers/` | Python, never in a run |

A Basilisk module is the only way to act in a step without Python and
without a change to Basilisk. The extension uses Basilisk's own way for
modules outside its tree.

### 3.2 How a run gets the link

`SimulationService` gets one optional attribute, as `live_feed` has it
today. With it, the service adds the two modules when it builds the run.

- **Without the link nothing is added.** The run is the run of today.
- **The random seeds do not move.** The modules join after the seeds are
  assigned, and they have none.
- **The link lives longer than one service.** A long run flies in segments,
  each with its own service (`engine/long_run.py`). The sockets, the
  counters and the record belong to one object for the whole run. Each
  segment gives it the start time of the segment.

### 3.3 What the cFS link shares

| Shared, in `cpp/link/` | Not shared |
|---|---|
| The primary header, the sequence counts and the length | The header after it: a policy class for each link. The trial has it as a template parameter |
| The copy of message fields into a packet | The byte order: big-endian here, the order of the processor in cFS. The writer class gets it as a parameter |
| UDP and TCP, the receive thread, the time limits, the address policy | How a run waits for the other program. The ground link never waits for an answer |
| The checked command with its refusal, and the record | The cFS function code and checksum |
| The table of packets from the description | The output format: XTCE here, cFS message structures there |

The trial's packet layer has no Basilisk header and no socket in it, so a
program without Basilisk can test it. Nothing else was done for cFS.

### 3.4 What stays cheap to add later

From section 11 of the brief:

- **Cheap:** a PUS header (another header policy), the cFS format, and a
  sender thread (section 6.3).
- **Cheap:** the CCSDS frame layer. It wraps the bytes between the packet
  layer and the transport.
- **Possible:** file transfer (CFDP) as one more APID with its own handler.
- **Not affected:** displays and procedures inside a tool, a view of a tool
  in the window, radio hardware.

## 4. The description of packets and commands

### 4.1 One source

`describe(scenario, spacecraft)` returns a `Description`: packets with
their fields, commands with their arguments, limits with their source, and
a version. The XTCE file, the C++ tables, the writers, the window and the
decoder of the tests all come from this one object. The trial proves the
principle: its XTCE file and its C++ tables have no second definition.

### 4.2 The packets of a run

| APID | Packet | From |
|---|---|---|
| `0x100` and up | One for each port of the flight software, as today | The export's capture |
| `0x200` | `ORBIT_AND_ATTITUDE`: position, velocity, attitude (MRPs), body rate | The spacecraft state message |
| `0x201` | `WHEELS`: speed, commanded and applied torque, available | The wheel messages, with only the wheels that exist |
| `0x202` | `POWER`: charge, capacity, net power, power of the arrays | The battery and array messages |
| `0x203` | `SUN`: illumination factor, Sun direction in the body frame | The eclipse and Sun sensor messages |
| `0x204` | `DATA_STORAGE`: stored data, capacity, net rate | The storage message |
| `0x205` | `TANKS_AND_THRUSTERS`: propellant mass, thruster on-time factor | The tank and thruster messages |
| `0x206` | `CONTACTS`: for each ground station visible or not, elevation, range | The access messages |
| `0x207` | `JOINTS`: angle and rate of each array drive and arm joint | The joint messages |
| `0x300` | `COMMAND_ANSWER` | Section 7.2 |
| `0x301` | `EVENT` | Section 4.4 |
| `0x302` | `LINK_STATUS`: packets sent and not sent, commands accepted and refused | The link itself |
| `0x400` | All commands | The ground tool |

- The state packets hold the quantities of the result series that the app
  already shows. A packet exists only when the scenario has the part.
- The user selects packets and gives each one its interval. The default is
  one set for each simulated second, as today (TLM-4).
- A packet of a port has all places of the Basilisk message, for example 36
  wheels. The state packets have only the parts that exist.
- A name has the form `<packet>__<field>_<index>`, as today.

### 4.3 The commands of a run

A command acts through a message that a Basilisk module already reads. No
command writes into the memory of a module.

| Command | Acts through | Available when |
|---|---|---|
| `SET_WHEEL_AVAILABLE` (wheel, 0 or 1) | `RWAvailabilityMsg` of the flight software | The scenario has wheels and flight software (flown in the trial) |
| `SET_DEVICE_POWER` (device, 0 or 1) | The device message (`DeviceCmdMsg` or `DeviceStatusMsg`) of an instrument, a transmitter or a load | No flown plan commands the same device |
| `LINK_TEST` | Nothing. It gets an answer | Always |
| Each command of a flight software program | The command handler of the SIL contract (Q1) | The program declares it |

- **A program declares only names and the count of numbers** (SIL contract
  version 3). Units, ranges and argument names come from an optional table
  in the scenario. Without it, an argument is `ARGUMENT_1`, a finite number.
- To write the files, SMS starts the program once, reads its declaration
  and stops it. The user chose this program for the run.
- **Pointing modes are not in the first version.** The mode switch of the app
  is a Python module in the step (`engine/mode_manager.py`). A live command
  to it needs its migration first.

### 4.4 The events

The event list of a run is made after the run, from its recorded series. A
live packet cannot wait for that. The plan has two sources (Q3):

1. **A small detector in C++.** It compares the messages of this step with
   the last step. It has five kinds: eclipse, contact, thruster, wheel at its
   limit, battery at its limit.
2. **The events that a flight software program reports**, with their text.

A live event has the time of its step. The final list finds the time between
two steps, so the two times differ by up to one step. The page and the
manual say so.

### 4.5 The limits

| Limit | Source in the scenario | XTCE |
|---|---|---|
| Wheel speed | The largest speed of the wheel | Critical at the limit, warning at 90 % |
| Battery charge | `min_soc` of the operations plan, if it is there | Critical below it |
| Data storage | The capacity | Warning at 90 %, critical at 100 % |
| Propellant | The empty tank | Critical at 0 kg |

Each limit names its source in its XTCE description. A limit that the
scenario does not have is not invented: the packet then has no alarm. The
90 % is a number of SMS, so it is a parameter of the app with its reason.

### 4.6 The version rule

- **Version 1** is the layout of today. **Version 2** is the layout of this
  plan. The number is in the XTCE file.
- A change that moves a byte or changes a meaning gives a new version.
  A new packet or command at the end does not.
- Each description also has an identifier: 32 bits of a SHA-256 hash of
  all that the bytes depend on. **Each command carries it.** A ground tool
  with the file of another scenario gets the refusal `OTHER_DESCRIPTION`,
  and its command cannot do something else by accident.
- **Nothing of version 1 breaks.** The export keeps its `icd.xtce.xml`
  byte for byte. `sil --telemetry-port` keeps sending version 1, from the
  C++ link. The new option sends version 2 with its own file,
  `ground_link.xtce.xml`.

## 5. The time layout

**Recommendation: CUC with 4 + 3 octets and its preamble `0x1F`, then the
exact simulation time as a data field.** CUC is the CCSDS unsegmented time
code (CCSDS 301.0-B-4), here from its own epoch, 1958-01-01 TAI.

| Octets | Field |
|---|---|
| 0 to 5 | Primary header, with the secondary header flag set |
| 6 | `0x1F`: CUC, epoch 1958 TAI, 4 octets of seconds, 3 octets of fraction |
| 7 to 13 | The time: seconds and 2⁻²⁴ s |
| 14 to 21 | `SIMULATION_TIME`: nanoseconds from the start, as today |
| 22 | The written flag, as today |
| 23 and up | The fields |

The reasons, from the trial's table:

1. **It needs no scenario epoch in the tool.** Today's layout does, and a
   wrong epoch gives wrong times without an error.
2. **It is the only standard layout that both readers get right** from the
   XTCE file alone. With 4 + 4 octets Yamcs is wrong by 136 years. With the
   day-segmented code (CDS) it is wrong by the 37 leap seconds.
3. **It has no leap second problem.** TAI has none.
4. **Its step of 60 ns** is far below the milliseconds that Yamcs keeps. The
   exact time stays available in the next field.

**A small approximation.** The simulation counts in TDB. The packet adds the
simulated seconds to the TAI time of the epoch. The two clocks differ by a
periodic term of at most 3.4 ms. The model page gives this number.

## 6. The telemetry link

### 6.1 Order in the step

`GroundTelemetry` runs last. It copies the fields that are due from the
messages into one buffer, and gives the buffer to the transport. It writes
no message, so no module can read something from it.

### 6.2 UDP and TCP

| | TCP (default) | UDP |
|---|---|---|
| Who opens | The run listens, the ground tool connects | The run sends, the ground tool listens |
| Loss | None: 30,247 of 30,247 in the archive | 654 of 30,247 lost, and the run cannot see it |
| A slow ground tool | The run waits for it, 5 s at most, then closes the connection | Packets are lost |
| Commands | The same connection | A second port |

- **Why TCP is the default:** a missing packet looks like a defect of the
  simulation. "Sent" is then also a true word.
- The count of UDP counts what the computer refused to send. **The brief asks
  for a correct count of lost packets. UDP cannot give it.** The receiver can:
  each packet type has its own sequence count. The page and the manual say
  this in words.
- Before the first step, the run waits for the ground tool to connect, with
  a time limit that the user sets. "Start without it" is one click.

### 6.3 Time in the step

The trial measured 23 µs (median) and 62 µs (99 %) for 7 packets in each
step. Of this, 1.6 µs makes the packets. The rest is the system call.

The plan keeps the call in the step. It is simple, it keeps the order, and
no packet waits in a queue at the end. A thread that sends would leave about
2 µs in the step. It is cheap to add if a paced run needs it.

### 6.4 Several spacecraft, batches and long runs

- **Several spacecraft:** the next port for each one, as today (TLM-6). Each
  has its own XTCE file, because each has its own parts.
- **A Monte Carlo batch, a sweep and a solve send nothing**, as today
  (TLM-7). Their cases run at the same time, and nobody follows them live.
- **A long run** keeps one connection over all its segments (section 3.2).

## 7. The command link and exact replay

### 7.1 From the packet to the step

1. A thread in C++ receives the bytes and puts whole packets into a queue.
2. In each step, `GroundCommands` runs right before the flight software. It
   takes all packets that are in the queue at that moment.
3. It checks the APID, the identifier of the description, the code and the
   length. Each number must be finite and in its range.
4. An accepted command goes into the record with **the time of this step**.
   Then it acts, in this step.
5. It sends the answer in the same step.

A command that comes during a step thus acts in the next one. A command after
the last step has no effect. The run reports how many came too late.

### 7.2 The answer

`COMMAND_ANSWER` has the code, the sequence count of the command, the
reason, the number of the bad argument, and the two counters. The reasons:

| Reason | Meaning |
|---|---|
| `NONE` | Accepted, and in force in this step |
| `NOT_A_COMMAND` | Wrong version, type or APID in the primary header |
| `UNKNOWN_COMMAND` | The description has no command with this code |
| `WRONG_LENGTH` | The number of octets does not fit the arguments |
| `OUT_OF_RANGE` | An argument is out of its range or not a number |
| `OTHER_DESCRIPTION` | The ground tool has the file of another scenario |
| `REFUSED_BY_THE_PROGRAM` | The flight software program said no. The event packet has its text |

The XTCE file links each command to its answer with an `AcceptedVerifier`.
Yamcs shows "Accepted: OK" from this alone, without code. On TCP, bytes
that are not a packet end the connection, because the next packet cannot be
found. The run goes on.

### 7.3 The record

`commands.txt`, in the form that `replay --commands` reads today:

```
294000000000 SET_WHEEL_AVAILABLE 2 2 0
539000000000 SET_WHEEL_AVAILABLE 2 2 1
```

The line has the time in whole nanoseconds, the name, the count and the
arguments with 17 digits. The link writes the line before the command acts. A
run that stops there has it in its record.

The provenance of the run says "live commands took part", with the count,
the name of the record and its hash. **A replay of the run uses the record,
not the scenario alone.** Compare runs shows it as a difference.

### 7.4 Why a replay is exact

1. A run without the link is repeatable: the same scenario and seeds give
   the same bits. The tests of today prove this.
2. The ground tool can reach the run through one place only: the outputs of
   `GroundCommands`. The receive thread touches the queue and nothing else.
3. These outputs depend on the commands and on the step in which each one
   is taken. They do not depend on when it arrived within the step.
4. The record has both, without rounding. The time is a whole number of
   nanoseconds. 17 digits give back each 64-bit number exactly.
5. In the replay, the same module gives each command at the same step, at
   the same place in the step. So each step has the same inputs.

**Measured:** 0 of 20 replays differ, with 240 commands in 223 steps, and
each run differs from the run without commands. Two commands from Yamcs over
UDP and over TCP: 0 series differ. A flight software program: "all outputs
match" with zero tolerance.

**The design keeps two details** that the trial found:

- The scenario's own commands give a time in seconds as a decimal number. It
  is up to 1 ns off in a run of a year. The replay therefore reads the record,
  and never converts it into scenario commands.
- In a long run, the record has the time from the start of the whole run, not
  of the segment.

### 7.5 Commands to a flight software program

Today the Python bridge exchanges each step with the program. The decision
NP-2 lists it as a time-critical path that stays until the owner approves its
migration. The C++ link receives, checks, records and answers. The last part,
from the link to the program, goes through this bridge.

The trial did this with the existing `CommandPlan`. The step and the record
are fixed in C++ before Python sees the command, and the run waits for the
bridge in each step. So the moment at which Python runs cannot change a
result. But a few lines join a listed path, and the rule forbids this. **This
is question Q1.**

## 8. The writers

### 8.1 The interface

```python
@dataclass(frozen=True)
class GroundToolWriter:
    key: str                 # "yamcs"
    label: str               # "Yamcs"
    transports: tuple        # ("tcp", "udp"): what the tool can use
    commands: bool           # whether the tool can send commands
    write: Callable[[Description, LinkSettings, Path], list[WrittenFile]]
    next_steps: str          # what the user does with the files, for the page
```

- A plugin adds one with `api.add_ground_tool_writer(...)` in its `register`
  function. This is the entry point group of today,
  `spacemissionstudio.models`. A plugin that fails is left out with its
  reason, also as today.
- The writers of SMS register in the same way, so a new writer needs no
  change in the core.
- A writer gets data and returns files in a folder of the user. It starts no
  program and opens no connection. A test runs each writer with the network
  guard on and with the start of programs refused.
- It never overwrites a file that it did not write.

### 8.2 No writer

Without a writer, the user gets the XTCE file and a page of text: the
address, the transport, the packets and the commands. This is enough for a
tool that reads XTCE.

### 8.3 The Yamcs writer

It writes one folder that Yamcs uses as its configuration folder:

| File | What it holds |
|---|---|
| `yamcs.yaml` | The server, on this computer only |
| `processor.yaml` | Alarms on, for the limits |
| `mdb/<scenario>.xtce.xml` | The description |
| `instance-templates/<scenario>/` | A template for an instance: link, packet time, time service, database, archive, commands |

- **Repeated runs:** the user makes one instance for each run from the
  template. This is the solution that Yamcs itself names. The trial did it in
  the web page of Yamcs: a name, then **Create**.
- The writer fills in the path of the XTCE file and the ports, so the user
  types only the name of the instance.
- **Nothing depends on the scenario epoch** (section 5).
- `speed: 0` in the time service keeps the clock at the last packet.

A push of events or of a timeline through the Yamcs API is not proposed. The
event packet does the same for each tool.

### 8.4 The AIT writer

**Possible at a small cost, for telemetry only.** The trial's writer has 85
lines. AIT read 9,455 values, and 0 differ. Its command encoder has a fixed
form of its own (section "AIT" of the trial). A command would need Python
code of the user in AIT, and a writer writes files only.

Recommendation (Q5): include it. A second tool without XTCE proves that the
interface is not made for Yamcs. The page says "telemetry only".

## 9. The link in the window, the command line and the API

### 9.1 Where it is

| Place | What |
|---|---|
| **Scenario**, a new page **Ground link** | Which packets go out and how often, and the table of command names, units and ranges |
| **Run**, a new section **Ground link** | On or off, transport, port, commands allowed. **Write files for...**, **Open folder** |
| **Run**, while a run goes on: a panel like the SIL panel of today | The live view of section 9.3 |
| **Results › Ground Link** | The same tables after the run, the record, **Repeat with these commands** |
| **Help**, the glossary and the tooltips | Space packet, APID, sequence count, container, parameter, XTCE, telemetry, command, CUC, ground tool |

**On or off and the port are not in the scenario file.** They belong to the
run, as `--telemetry-port` does today. So a file from another person never
opens a port.

### 9.2 The section on the Run page

```
Ground link                                              [ On  o ]
  Transport   [ TCP v ]     Port  [ 10015 ]     This computer only
  [x] Take commands from the ground tool
      The run records each command. You can repeat the run with them.
  [x] Wait for the ground tool before the first step, up to [ 60 s ]

  Files for   [ Yamcs v ]   [ Write files... ]  [ Open folder ]
      Written 2026-12-29T02:31:00Z. They fit this scenario.
  How to: See a run in Yamcs
```

When the scenario changes, the last line says "These files are for an older
version of the scenario. Write them again."

### 9.3 The live panel

```
Ground link    (o) Connected   127.0.0.1:10015   TCP
  Packets sent 12,480   Not sent 0   Commands accepted 2   Refused 1
  This run took live commands. Record: runs/0142/commands.txt   [ Open folder ]

  Packets                                    Commands
  APID   Name                Every  Sent  Last time        Time       Command              Arguments   Result
  0x200  ORBIT_AND_ATTITUDE  1 s    1783  00:29:43Z        294.0 s    SET_WHEEL_AVAILABLE  2, 0        Accepted
  0x201  WHEELS              1 s    1783  00:29:43Z        410.5 s    SET_WHEEL_AVAILABLE  7, 0        Refused: WHEEL is 7,
  0x301  EVENT               -         4  00:21:10Z                                                    allowed 1 to 4
  ------------------------------------------------
  ORBIT_AND_ATTITUDE, APID 0x200 (512)
  position_0     -1,374,487.813   m
  position_1      ...
```

- **States**, each with an icon and a word: Off, Waiting for a ground tool,
  Connected, Sending (UDP cannot tell if anybody receives), Closed with its
  reason.
- **Decoded fields:** the link keeps a copy of the last packet of each type.
  The page asks for the selected one four times each second, decodes it in a
  worker with the description, and shows it. The run does not wait for this.
- Names and numbers stand together, and both can be copied.

### 9.4 The errors

| Cause | Text |
|---|---|
| The port is in use | Port 10015 is in use by another program. Close it, or choose another port. |
| Nobody connects | No ground tool connected in 60 s. Start it, or start the run without it. |
| The tool closes | The ground tool closed the connection at 1200 s. The run goes on. It can connect again. |
| The tool does not read | The ground tool did not read for 5 s. The link closed the connection. The run goes on. |
| A command of another scenario | The ground tool has the files of another scenario. Write the files again and load them. |
| The link is not in this install | This install has no ground link. It is in the installers for Linux and Windows. |

### 9.5 The command line and the API

| Function | Command line | Python API |
|---|---|---|
| Write the files | `ground-link files SCENARIO --out FOLDER [--tool yamcs]` | `api.ground_link_files(...)` |
| List packets, commands and limits | `ground-link describe SCENARIO` | `api.ground_link_description(...)` |
| Run with the link | `run` and `sil`: `--ground-link tcp:10015`, `--ground-commands` | `ground_link=GroundLink(...)` |
| Repeat a run with its commands | `run --repeat-commands FILE` | `GroundLink(repeat=...)` |
| See the counters and commands | In the report of the run | `result.ground_link` |

### 9.6 The first-time path

There is one how-to for each tool with a writer. "See a run in Yamcs" starts
on a clean computer:

1. Install Java. Unpack Yamcs.
2. Write the files. Start Yamcs with them.
3. Create an instance. Start the run.
4. Open a parameter. Send a command.

**How it is tested:**

1. A CI job does the same steps in the same order on a clean machine. It
   uses the commands of the page, copied from the page by the test. If the
   page changes, the test changes.
2. Once before the release, a person does it by hand on a clean Linux and a
   clean Windows computer. The steps and the time go into the trial README.
3. The owner, or a person who knows SMS but not Yamcs, does it once with
   the page only (Q7). Each place where this person stops gets a fix.

## 10. Network, build and licences

### 10.1 Another computer (design only, not built)

A new purpose `ground_tool` in `network.py`:

- **One address that the user types**, as a number and not as a name, so no
  name lookup is necessary. The default is no address. Offline mode refuses
  it.
- `network.permit_ground_tool(address, port)` checks the policy, writes the
  line to `network.log` and returns a permission object. **The C++ transport
  binds or connects to an address that is not 127.0.0.1 only with this
  object.** Without it the function has no address argument at all, as in the
  trial.
- With TCP, the run accepts a connection from this address only. It closes
  each other one and logs it.
- Commands from another computer are a second switch. Space packets have no
  password. The page says that anybody at that address can command the run.
- **The same log:** Python writes "open" before the run and "closed" with the
  counts after it. C++ gives refused connections to Python after the run.

**Tests:** a C++ test asks for `192.0.2.1` without the object and gets a
refusal before a socket exists. A test reads the source: only
`cpp/link/transport.*` may contain a socket call. A test looks at the open
ports of a process with the link on, and finds 127.0.0.1 only.

### 10.2 The build

- The extension needs the headers and the SWIG files of exactly the
  Basilisk in the app. `bsk-sdk` 2.13.0 has them. It is a **build tool** and
  is in no package. It brings SWIG and `libclang` to the build computer (Q2).
- One extension for each pair of Python and Basilisk version. The app checks
  the version when it loads the extension. If it does not fit, the link is
  "not in this install", and everything else works.
- **Linux:** the build of the C++ libraries of today
  (`packaging/build_core.sh`) gets one more target. The trial's file needs
  glibc 2.34, the limit of the package. It also needs the C++ runtime of GCC
  13, so the build must link this runtime statically or use the older one.
- **Windows:** GCC of MSYS2, as for the other libraries (CPP-5). SMS builds
  its own Basilisk with this compiler, so the C++ parts fit together. An
  install from source with the official Basilisk package has no link there.
- A source install has no link, as it has no `sms_core`. The user can build
  it and name it in an environment variable.

### 10.3 Licences, from the licence texts

| Item | Use | Licence, and where it was read |
|---|---|---|
| Yamcs 5.14.3 | CI test, downloaded | AGPL v3 for the core, LGPL v3 for the API: the project files of its source and its README. The source has no licence file of its own |
| `space_packet_parser` 6.2.0 | CI test | BSD, 3 clauses: the text in the package |
| AIT-Core 3.1.2 | CI test | MIT: `LICENSE.txt` |
| `bsk-sdk` 2.13.0 | Build | ISC: the text in its files |
| Open MCT | None | Apache 2.0: `LICENSE.md` |
| OpenC3 COSMOS 7.0.0 | None | "OpenC3 Builder's License". It is not an open-source licence. No CI job uses it |

SMS uses the programs as separate programs, and exchanges packets with them.
No licence of a ground tool applies to SMS. No code of a ground tool is in
this repository. The XTCE schema is part of `space_packet_parser`, so the CI
test takes it from there.

### 10.4 The check "no code of a ground tool"

A new release check looks into the wheel, the Linux package and the Windows
setup. It fails for a Java archive, for a package or module with the name of
a ground tool, and for an import of one. It also fails for a file with an
AGPL notice. Texts and the class names in a writer's configuration are
allowed, and listed one by one. A test proves that the check finds a planted
file.

## 11. Test plan and the first measured numbers

"Measured" is from the trial. The tolerance is what Phase 2 must meet.

| Requirement (brief section 7) | Test in Phase 2 | Measured | Tolerance |
|---|---|---|---|
| No effect without the link | The golden files of all templates | Not touched | Identical bytes |
| The link does not change a run | All templates, with and without the link | 0 of 45 series, template 07 | Identical bits |
| Valid XTCE | Each template's file against the schema | Valid | Valid |
| Two independent readers | Yamcs and `space_packet_parser`, each value | 0 of 9,882 differ in each | 0 |
| Values against the results | The Yamcs history against the results | 0 differ | 0 |
| Time in the ground tool | Paced at 1, and at full speed | 1 ms at about 900 times real time | 1 ms, the step of Yamcs |
| Loss with TCP | A long run of 1 million packets | 0 of 30,247 | 0 |
| Count with UDP | The sender's count and the receiver's sequence counts together give the loss | 654 of 30,247 lost | The sum is exact |
| Commands | From Yamcs, over TCP and UDP | Both work, with the answer | Answer in the same step |
| Exact replay | 20 random runs, a long run in segments, a program | 0 of 20 differ | Identical bits |
| Writers | A clean Yamcs with only the files. Two runs, both in the archive | 427 and 427 packets | All packets |
| No Python in the step | A count of the Python calls in each step, in all threads | 194 and 194, template 07 (GL-65) | The link adds none |
| Time in the step | 7 packets in each step | 23 µs median, 62 µs for 99 % | A median below 100 µs in CI |
| Robustness | The four cases of the trial, and random bytes | The run went on in each | The run goes on, with its text |
| Network | Section 10.1 | - | Refused |
| Platforms | All of this on Linux and Windows | Linux only | Both |
| First-time path | Section 9.6 | By hand on Linux, in the web page | Steps and time recorded |

**CI:** a new job runs the C++ tests on both platforms, and the Yamcs tests
on Linux. It downloads the pinned Yamcs package and checks its SHA-256
(`bd8269f0…279b9a` for 5.14.3). A failed download fails the job with this
reason, and does not skip it.

## 12. Milestones

The order of the brief, with one change. **Milestone 1 also proves the
Windows build.** The trial could not run there, and all later work depends on
it. All milestones go into the branch `feature/ground-link`. One last pull
request brings it into `develop`, as the brief says.

| Milestone | Scope | Pull requests | Acceptance | Size |
|---|---|---|---|---|
| M1 Description and build | The description, version 2, the XTCE file, state packets, limits. The empty extension built for Linux and Windows in CI, and loaded in both apps | 2 | Schema and two readers for all templates. The extension loads on both platforms | L |
| M2 Telemetry | The C++ link with TCP and UDP, event packet, segments, several spacecraft. Command line and API. `--telemetry-port` moves to C++ with the same bytes | 2 | The rows of section 11 for telemetry. The new packets of version 1 are byte-identical to the Python ones | L |
| M3 Commands | Receipt, answer, record, replay, provenance, SIL programs (after Q1) | 2 | The rows for commands and replay | L |
| M4 Writers | The interface, Yamcs, AIT, the CI job with both tools | 2 | The rows for writers | M |
| M5 Window | The scenario page, the run section, the live panel, the page in **Results**, the how-to, the glossary | 3 | GUI tests, pictures in both themes, section 9.6 step 1 | L |
| M6 Packaging and records | Both installers, the check of 10.4, notices, manual, model page, compliance documents, the statement "no direct link". The network purpose, if Q4 says yes | 2 | A release dry run, section 9.6 steps 2 and 3 | M |

Sizes, with tests: M is about 1,000 lines, L is 2,000 to 3,000 lines.

M6 also corrects one sentence of the manual. It says that Open MCT can load
the XTCE file. Open MCT shows data and needs a telemetry source behind it.

## 13. Risks

| Risk | Effect | Treatment |
|---|---|---|
| The extension does not build or load with GCC on Windows | No link on Windows | M1 tests it first. If it fails, stop and report |
| A new Basilisk version | The extension must be built again, and `bsk-sdk` must exist for it | The version check at load. The upgrade list of Basilisk gets a step |
| A long simulation waits for a slow tool | The run is slower | The time limit of 5 s, and the page shows the wait |
| A ground tool changes its behaviour | A CI job fails | The version is pinned. An update is a pull request of its own |
| The Yamcs download is not available | The CI job fails | A clear text. The job is separate from the main tests |
| Users expect that UDP counts lost packets | Wrong trust | TCP is the default, and the page says it in words |
| The live event and the final event have different times | Confusion | Section 4.4: both texts say what the time is |
| A command reaches the wrong scenario | A wrong run | The identifier in each command |

## 14. Questions for the owner

**Answered on 2026-12-29: "As per your recommendations".** Thus the right
column is the decision (GL-11 to GL-20).

| # | Question | Recommendation |
|---|---|---|
| Q1 | How does a live command reach a flight software program, while the Python bridge exists (7.5)? (a) A few lines in the existing bridge, as an exception to NP-1. (b) First move the exchange of `sil/` to C++, then connect it. (c) First version without commands to programs | **(a).** C++ fixes the step and the record before Python sees the command, so its timing cannot change a result. (b) is larger than this whole feature. It then takes these lines with it |
| Q2 | Allow `bsk-sdk` 2.13.0 (ISC) as a build tool in CI and in the package build? It is in no package. The alternative is the source tree of Basilisk in this repository, but it has another version (2.14.0b0) | **Yes.** It is the way that Basilisk's developers give for this |
| Q3 | Live events: (a) a small C++ detector for five kinds, and the events of a program. (b) Only the events of a program. (c) None | **(a),** with the time of the step, and the text that the final list is more exact |
| Q4 | Build the network purpose for a ground tool on another computer (10.1)? | **Not in the first version.** The design keeps it cheap. Decide after the first use |
| Q5 | The AIT writer, for telemetry only (8.4)? | **Yes.** It is small, and it proves that the interface is neutral |
| Q6 | TCP as the default (6.2)? | **Yes.** UDP lost packets on one computer |
| Q7 | Will you, or a person who does not know Yamcs, do the first-time path once (9.6)? | **Yes, once, before the release** |
| Q8 | A new block `ground_link` in the scenario file: packets, intervals, command table (one schema step and a migration)? The port and the switch stay out of the file | **Yes** |
| Q9 | Commands to pointing modes need the mode switch in C++ (4.3). Plan it? | **Later,** with the audit of the time-critical paths |
| Q10 | Leave OpenC3 COSMOS out, because of its licence? A user can still connect it with their own files | **Yes** |

## 15. Decisions taken without asking

They follow the brief or the simplest way. The record is
`changes/decisions/2026-12-29-ground-link-phase-1.md`.

- **GL-1:** A Basilisk extension, because nothing else acts in a step without
  Python and without a change to Basilisk.
- **GL-2:** The layout: CUC 4 + 3, then today's fields without a change.
- **GL-3:** `icd.xtce.xml` of an export and `--telemetry-port` stay at
  version 1. No golden file changes.
- **GL-4:** Commands act through Basilisk messages only.
- **GL-5:** The step of a command is the first one that finds it. The record
  has this time in whole nanoseconds.
- **GL-6:** Each command carries the identifier of its description.
- **GL-7:** One instance of Yamcs for each run.
- **GL-8:** The switch and the port belong to the run, not to the file.
- **GL-9:** Writers join through the plugin function of today.
- **GL-10:** The packets go out in the step, without a second thread.

**Authorisations of the brief's section 4.** Phase 1 used none in the app. The
design uses TLM-3 (commands in) and TLM-1 with FSX-5 (a new version). TLM-2
stays. The trial downloaded the ground tools to a temporary folder.

## 16. What was not verified

- **Windows.** No part of the trial ran there. The risk is in M1.
- **A run in segments** and **several spacecraft** with the link.
- **A paced run** with the link. The time at real time was not looked at.
- **The state packets** other than `ORBIT_AND_ATTITUDE`, `SET_DEVICE_POWER`,
  the event detector and `LINK_STATUS` are design only.
- **The battery, storage and propellant limits.** Only the wheel limit was
  shown in Yamcs.
- **Random bytes on a TCP connection.**
- **The pages.** Nothing was built for them. The texts and pictures of
  section 9 are proposals.
- **The first-time path from a clean computer.** The trial did the steps in
  the web page of Yamcs, on a computer that had Java.
- **The loss of UDP on other computers.** It depends on the receiver.
- **The licence file of Yamcs.** The source gives the licence in its project
  files and in its README only.
- **The XTCE standard page** of the OMG was not reachable. The schema came
  from `space_packet_parser`.
