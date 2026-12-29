# Trial: a ground link in C++, with Yamcs and AIT

Phase 1 of the [ground link](../../ground-link/GROUND_LINK_BRIEF.md) asked
if a run can send telemetry to a ground tool and take commands from it,
with standards only. A trial, not a feature: the app does not use this
folder. The design that follows from it is the
[plan](../../ground-link/GROUND_LINK_PLAN.md).

**Answer: yes, with no change to the app, to Basilisk or to a ground
tool.** A small Basilisk extension in C++ sent all packets of a run of
template 07 to Yamcs, and a second reader agreed on each value. Commands
from Yamcs changed the run. The replay of each record gave the same run,
bit for bit. AIT read the same packets with three generated files.

## How it works

The description makes the XTCE file and the tables of the C++ link from one
source. Two Basilisk modules do the work of a step: `GroundCommands` runs
right before the flight software, and `GroundTelemetry` runs last. A thread
in C++ receives the commands. Python sets the modules up before the run and
reads the counters after it.

| File | What it is |
|---|---|
| `description.py` | The one source of the packets, the commands and the limits |
| `cpp/space_packet.hpp` | The packets and the command check, without Basilisk and without a socket |
| `cpp/transport.hpp` | UDP, or one TCP connection for both directions, on 127.0.0.1 |
| `cpp/groundLink.*`, `cpp/CMakeLists.txt` | The two Basilisk modules and their build with `bsk-sdk` |
| `fly.py` | Puts the modules into a run of the app |
| `commanded_program.py` | A flight software program that takes a command |
| `yamcs/` | The Yamcs configuration: a server, and a template for an instance |
| `ait_files.py`, `ait/trial_reader.py` | The files for AIT, and a plugin that writes the values that AIT decoded |
| `trial_yamcs.py` | Starts Yamcs and asks its HTTP API |
| `trial.py`, `time_layouts.py` | The measurements |
| `results/` | The numbers of this page |

## What the trial measured

Template 07 (4320 s, 4321 steps, 4 reaction wheels) on a cloud computer
with 4 cores: Linux x86_64, Basilisk 2.13.0, Yamcs 5.14.3 and
`space_packet_parser` 6.2.0.

### The brief's tests, with a real export and a real SIL run

| Test | Result |
|---|---|
| Yamcs loads the XTCE file of a real export (6 ports) | 152 parameters, 7 containers, 0 commands, no error |
| A real SIL run with the app's own packets over UDP | 25,926 packets sent, "0 could not be sent". Yamcs archived 25,746 and 25,785 in two runs |
| The XTCE file against the XTCE 1.2 schema | Valid, for the export and for the trial's own file with commands |
| Two readers, 427 packets, 9,882 values | 0 values differ from the sent ones, in each reader |
| Faster than real time | About 900 s of simulation in 1 s. The Yamcs mission time followed |

**UDP lost 0.5 % to 0.7 % of the packets on this one computer, and the
sender cannot see it.** The loss is in the receive buffer of the reader.

### The C++ link

7 packets in each step, no rate limit:

| | UDP | TCP |
|---|---|---|
| Packets sent | 30,247 | 30,247 |
| Packets in the Yamcs archive | 29,593 | 30,247 |
| Yamcs values that differ from the results of the run | 0 | 0 |
| Series of the run that the link changed | 0 of 45 | 0 of 45 |
| Time in a step, median | 29 µs | 23 µs |
| Time in a step, 99 % of the steps | 73 µs | 62 µs |
| Largest time in a step | 0.69 ms | 0.62 ms |

- To make the 7 packets takes 1.6 µs (median). The rest is the call that
  sends them.
- The sender of today (Python, 6 packets) takes 22 µs. The C++ sender takes
  16 µs for 7 packets in the same test, where nobody reads.
- A profiler counted the Python calls while Basilisk runs: 50 without the
  link and 50 with it. **These two figures are too low.** Basilisk steps in a
  thread of its own, and `sys.setprofile` does not see that thread. A count
  in all threads (`sys.monitoring`, 2026-12-29, the built link) gives 194
  calls in each step of template 07, with the link and without it. They come
  from the app's own models. The conclusion stays: the link adds none.

### Commands

| Test | Result |
|---|---|
| Two commands from Yamcs in a run, over UDP and over TCP | Taken. Yamcs shows "Accepted: OK" for each one |
| The effect of the commands | 41 to 43 of 45 series changed |
| The replay of the record | 0 series differ, over UDP and TCP |
| 20 runs with 240 commands at random times, each replayed | 0 of 20 replays differ |
| Six bad packets | Each refused with its reason, and the run went on |
| A value out of range, typed in Yamcs | Yamcs refuses it before it sends it, from the range in the XTCE file |
| A command for a flight software program (SIL) | Taken at 204 s. The app's replay says "all outputs match". The run with the record as scenario commands is the same |

### Robustness

| Case | What the run did |
|---|---|
| The port is in use | It did not start: "cannot use the port 10025: Address already in use" |
| No ground tool (TCP) | It ended in the same time, with 30,247 packets counted as not sent |
| The ground tool stops during the run | It went on, and counted the packets after that |
| The ground tool stays connected and does not read | It waited 5 s once, then closed the connection and went on |

No series of the run changed in the last three cases.

### The time layouts

Each layout had one run across the leap second of 2016 and one in 2030. The
table gives the largest error. "Packet time" is the time in the Yamcs
archive. "XTCE time" is the time that a tool finds with the XTCE file alone.

| Layout | Octets | Packet time, Yamcs | XTCE time, Yamcs | XTCE time, second reader | Yamcs needs |
|---|---|---|---|---|---|
| Today: nanoseconds from the start, leap seconds not counted | 8 | 1 s, after a leap second | 1 ms | 0 | The scenario epoch |
| Today, leap seconds counted | 8 | 1 ms | 1 ms | 0 | The scenario epoch |
| CUC, 4 + 4 octets (`9F04`) | 10 | 1 ms | 136 years | 0.3 µs | Nothing from the scenario |
| **CUC, 4 + 3 octets (`1F`)** | **8** | **1 ms** | **0.5 ms** | **0.3 µs** | **Nothing from the scenario** |
| CDS, days and picoseconds (`42`) | 11 | 1 ms | 37 s | 0 | Nothing from the scenario |

- Yamcs keeps a time in milliseconds, so 1 ms is the best that it can do.
- The errors of 136 years and of 37 s are errors of the Yamcs XTCE reader.
  It reads 8 octets as a signed number, and TAI passed 2³¹ s in
  January 2026. For CDS it does not remove the leap seconds.
- CUC with 4 + 3 octets has a step of 60 ns. The exact simulation time
  stays in the packet as its own field.

### AIT

AIT-Core 3.1.2 read 427 packets with the files of a writer of 85 lines. Of
9,455 values, 0 differ.

- AIT has its own dictionaries, and no XTCE. The writer makes the telemetry
  dictionary, the limits and the server configuration.
- **AIT cannot send the link's commands without code of the user.** Its
  command encoder is fixed: an operation code, one byte for the size of
  the arguments, and zeros up to 106 bytes. It writes no space packet.
- AIT has no time code that starts in 1958, so the packet time is two plain
  numbers there.

## What the trial found

Answers to the items that the brief could not verify:

- **The parameter history was empty** because the API ends its search at the
  clock of the computer. A scenario in the future needs `stop` in the
  request. The web page finds the values.
- **The time API** is `POST /api/instances/{instance}:setTime`, with
  `time0`, `elapsedTime` and `speed`. The link does not need it:
  `speed: 0` in the time service keeps the clock at the last packet.
- **Repeated runs:** in one instance, the second run wrote over the first
  one (854 packets sent, 427 in the archive). With an instance for each
  run, each archive had its 427 packets.
- **`seqCountOffset: -1` loses packets.** It gives each packet the number 0.
  Two packets of one type in the same millisecond then overwrite each
  other. Use 0.
- **The replay of Yamcs** needs its `ReplayServer` service.
- **TCP** works with the `TcpTcTmDataLink` of Yamcs. The run listens and
  Yamcs connects. One connection carries telemetry and commands.

More findings:

- `space_packet_parser` calls the containers of the commands missing in its
  extra check of the structure. The file is valid. Its reader works.
- A request for the parameter history of Yamcs 5.14.3 can fail with
  `source=replay` after a very short run. The normal source works.
- A time in seconds as a decimal number cannot hold each nanosecond of a
  run of a year. The record therefore gives the time in whole nanoseconds.

### A first look, by hand

The trial also did the first steps of a new user in the Yamcs web page. It
started an unpacked Yamcs with only the folder `yamcs/`.
(Yamcs wants the name `template.yaml`, so the script renames
`template.yaml.jinja` in its copy.)

1. Click **Create instance**, then the template `sms-run`.
2. Type a name and the path of the XTCE file. Leave the other fields.
3. Click **Create**, then start the run.

The page of the parameter `STATE__r_BN_N_0` then showed its value, its unit
and the simulation time.

## What the trial did not try

- **Windows.** The transport is written for Linux.
- A ground tool on another computer.
- A run in segments (long runs) with the link on, and several spacecraft.
- A paced run with the link.
- Bytes that are not a packet on a TCP connection.
- Other versions of Yamcs, Open MCT and OpenC3 COSMOS.

## Repeat it

You need GCC 13, Java (the trial used 21), Yamcs 5.14.3 and Python with the
app. For AIT you need an environment with Python 3.11 and
`ait-core==3.1.2`. From `SpaceMissionStudio/`, in the app's Python
environment:

```
pip install bsk-sdk==2.13.0 cmake ninja space-packet-parser==6.2.0
cmake -S docs/developer/ground-link-trial/cpp -B /tmp/gl -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/gl
export PYTHONPATH=/tmp/gl/python
python docs/developer/ground-link-trial/trial.py --yamcs /path/to/yamcs-5.14.3 \
    --export /path/to/export --ait /path/to/ait-environment --work /tmp/gl-work
python docs/developer/ground-link-trial/time_layouts.py --yamcs /path/to/yamcs-5.14.3 --work /tmp/gl-time
```

The export is the flight software export of template 07, built in its
folder `build/`. Give a name such as `commands` at the end to run one part.

Yamcs has the AGPL v3 (its API the LGPL v3), AIT the MIT licence and
`space_packet_parser` the BSD licence with 3 clauses. This folder holds
none of their files.
