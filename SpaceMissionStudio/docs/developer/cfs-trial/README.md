# Trial: a run on the Software Bus of NASA cFS

Phase 1 of the [cFS interface](../../cfs/CFS_BRIEF.md) asked if a run can be a
node on the Software Bus of a real cFS that nobody changed. A trial, not a
feature: the app does not use this folder. The design that follows from it is
the [plan](../../cfs/CFS_PLAN.md).

**Answer: yes, with a link in C++ and no change to Basilisk, to the app or to
the source of cFS.** A small Basilisk extension sent the ports of the flight
software of template 07 to cFS. Each message came back with the same octets.
A limit of the run started a stored sequence in cFS, and its command switched
a reaction wheel off in the run.

## How it works

`CfsTelemetry` is the last module of a step. It waits for real time, then sends
the ports as datagrams to CI_LAB. TO_LAB sends messages back to a receive
thread. `CfsCommands` runs right before the flight software and gives it the
commands as a Basilisk message.

| File | What it is |
|---|---|
| `cpp/cfs_message.hpp` | The messages: headers, checksum, time and layout check, without a socket |
| `cpp/cfs_link.hpp` | UDP on 127.0.0.1, the receive thread with its time stamps, the copy to a second port |
| `cpp/cfsTrial.*`, `cpp/CMakeLists.txt` | The two Basilisk modules and their build with `bsk-sdk` |
| `cpp/cfs_probe.cpp` | Measures cFS without Basilisk |
| `cpp/cfs_sbn_probe.cpp` | Compares SBN with CI_LAB and TO_LAB |
| `cpp/pipe_probe.cpp` | How quick two pipes are in C++, for the comparison with Python |
| `cfs_tables.py` | Adds the schedule entry to a clone of cFS, and writes four tables for SC and LC |
| `fly.py` | Puts the modules into a run of the app |
| `trial.py` | The measurements with a run |
| `python_paths.py` | The measurements of the app's present Python paths |
| `results/` | The output of the programs, with the numbers of this page |

## What the trial measured

A cloud computer with 4 cores: Linux x86_64, Python 3.14, Basilisk 2.13.0, cFS
at `015aaa342a14c4737b507d67cc16f94dc2cf5f68`.

### The brief's tests, again

| Test | Tables of the sample mission | One more schedule entry |
|---|---|---|
| Messages that came back with the same octets | 60 of 60 | 150 of 150 |
| Round trip, smallest | 8.2 ms | 0.3 ms |
| Round trip, median | 241.5 ms | 5.2 ms |
| Round trip, largest | 487.4 ms | 10.4 ms |
| Lockstep, each message after the last answer | 2.3 steps each second | 100.2 steps each second |

- `make native_std.prep` took 6 s and `make native_std.install` 49 s.
- **The entry alone is not enough.** `TickRate` 100 makes each other entry 10
  times faster. `cfs_tables.py` therefore multiplies the other rates by 10.
- **Load:** CI_LAB takes 11 datagrams in each read. With 12 messages in a step
  the largest round trip goes from 5.7 ms to 16.2 ms, with 60 to 56.4 ms.
  None was lost.
- **Size:** 752 octets of data (768 with the header) arrive. One more octet,
  and the message is lost with no word about it.

### The time

- `SET_TIME` is late by 4 to 7 ms, because it waits for the next read of
  CI_LAB. The housekeeping of cFE TIME shows how late.
- `ADD_ADJUST` with this value brings the difference to less than 0.2 ms. It
  stays there for the 18 s of the measurement.
- 2030-01-01 00:00:00 UTC is 1,577,923,237 s: from 1980-01-01, in TAI, with
  37 leap seconds. The events of cFS then show the date of the scenario.

### Stored commands and limits, with generated tables

`cfs_probe sequence` loads the tables of `cfs_tables.py` and sends the monitor
message each 0.1 s.

| Test | Result |
|---|---|
| Two commands of an absolute sequence, for 12 s and 15 s | They left at 12.33 s and 15.33 s |
| A watchpoint and an actionpoint with a count of 3 | The sequence started in the sample with the third value under the limit |
| The command of the relative sequence | 135 ms after that sample |

- SC starts a sequence when it wakes up, and that is once each second. Thus a
  command can be up to 1 s late.
- SC does not load a sequence when it starts. It needs a load, a check, an
  activation and then the start command.
- The sample schedule does not wake LC. The trial sends the sample command of
  LC itself, right after the monitor message. LC then counts samples of the
  simulation.
- An actionpoint is passive after it acted. It needs a command to act again.
- LC refuses a table with fewer than 176 entries.

### The C++ link

Template 07 at a step of 0.1 s, with 6 ports. All of them fit into a message.

| Test | Result |
|---|---|
| cFS connected and silent, 30 s | 0 of 45 series differ from the run without cFS |
| Ports that came back | 301 of 301, 0 with other octets |
| Round trip | 9.78 ms median, 11.6 ms largest |
| Start of the send, after the due time of the step | 0.17 ms median, 0.83 ms largest |
| Time of the module in a step | 0.06 ms median, 0.08 ms for 99 % |
| Lockstep with no pace, 60 s of the scenario | 601 of 601 answers, in 6.0 s |
| A limit starts a sequence, and its command switches wheel 1 off | The third sample at 21.2 s, the command in the run at 21.7 s. 4 of 45 series differ |
| A copy of each message to a second port | All messages in both directions |

When something is wrong, the run goes on:

| Case | Result |
|---|---|
| cFS is killed after 4 s | 0 series differ. 69 answers counted as late |
| No cFS at the start | 0 series differ, after a wait of 5 s |
| Three messages with a wrong layout | All refused and counted, 0 series differ |
| The port is in use | The run does not start: "cannot use the port 2234 for the telemetry of cFS: Address already in use" |

The link said "connected" for 7 s after cFS had stopped. The design asks for a
sign of life each second.

### Pace

A step of 0.1 s at real time. The numbers are the time from the due time of
a step to its start.

| What waits | Nothing else computes: median, largest | Another Python thread computes | The same work in another process |
|---|---|---|---|
| `simSynch`, 10 ms (its default) | 2.6 ms early | 77 ms, 587 ms | |
| `simSynch`, 0.1 ms | 0.04 ms, 0.22 ms | 656 ms, 1516 ms | |
| The link in C++ | 0.21 ms, 0.60 ms | 426 ms, 713 ms | 0.19 ms, 0.26 ms |
| `sil/pacing.py` | 0.24 ms, 0.60 ms | 758 ms, 1438 ms | |

The third column changes from run to run, up to about twice.

**One hour (Phase 2, 2026-12-29).** Template 07 flew with the real cFS. It had
a step of 0.1 s and sent each message in each step. The computer did other
work at the same time.

| What | Result |
|---|---|
| Series that differ from the run without cFS | 0 of 45 |
| Messages to cFS, from cFS | 223,028 and 16,055 |
| Start of a step after its due time | 0.34 ms median, 0.53 ms for 99 %, 15.5 ms largest of 36,001 |
| Messages of a step on their way after its due time | 2.4 ms median, 4.0 ms for 99 % |
| Time of the link in a step | 0.06 ms median, 0.11 ms for 99 % |
| Clock of cFS minus that of the run | Within 0.2 ms, but for two jumps of 20 ms, after 20 and 50 minutes |

The jumps are ticks of 10 ms that cFS lost. Its OSAL waits for each tick with
`sigwait` and does not count one that comes while another waits
(`osal/src/os/posix/src/os-impl-timebase.c`). Nothing drifts between them.


**A run lags when another Python thread computes in the same process.** The
C++ link does not wait for Python, but the app's own models do. Template 07
calls 194.1 Python functions in each step, with the link and without it. They
belong to three models of the app. Basilisk steps in a thread of its own, so
`sys.setprofile` does not see these calls. `sys.monitoring` does.

### Is SBN quicker?

100 requests to cFE TIME, each with its answer:

| Link | Smallest | Median | 95 % | Largest |
|---|---|---|---|---|
| CI_LAB and TO_LAB, one more schedule entry | 5.60 ms | 6.64 ms | 6.90 ms | 7.67 ms |
| SBN, its receive task on | 0.06 ms | 0.21 ms | 186.7 ms | 186.9 ms |

SBN is quicker most of the time. Its slow answers come from its own wakeup.
The peer protocol also carries a hash of the cFS version.

### The present Python paths

| Path | Median | 99 % | Largest |
|---|---|---|---|
| The program's own step | 0.005 ms | 0.010 ms | 0.05 ms |
| The round trip that the report of a SIL run shows | 0.48 ms | 1.36 ms | 3.3 ms |
| The whole step of the bridge | 0.84 ms | 1.78 ms | 3.7 ms |
| The same, with packets to a UDP port | 0.97 ms | 2.46 ms | 3.5 ms |
| Firmware, one wheel | 0.30 ms | 0.75 ms | 3.3 ms |
| Firmware, a step of four wheels | 1.79 ms | 3.22 ms | 6.1 ms |
| For comparison: the same octets over pipes in C++ | 0.09 ms | 0.30 ms | 0.8 ms |

More than 99 % of a step is outside the flight software. The plan has the list
of all paths and the proposal (section 13).

## What the trial found

The answers to the items that the brief did not verify:

- **`bsk-sdk`:** version 2.13.0 works with Python 3.14 on Linux. An extension
  reads and writes the messages of the flight software. The ground link
  (pull request 644) builds with it on Windows.
- **`simSynch`** keeps the pace, with `accuracyNanos` at 100,000. Its default
  of 10 ms lets each step start early.
- **Sequences and limits** work with generated tables, as above.
- **Two computers:** a cFS in a network of its own, at another address, sent
  200 of 200 messages back, in 9.8 ms (median). This was a small script that
  is not in this folder. It had no delay and no loss.
- **Message IDs:** the sample mission uses 97. `0x0A00` and `0x1A00` are free.
  `0x0900` belongs to the second processor of the sample mission.
- **SBN** is no better first choice, as above.

More findings:

- **cFS listens on each network of the computer** (`0.0.0.0`, ports 1234 and
  3234). CI_LAB takes commands from anybody.
- CI_LAB and SAMPLE_APP accept a command with a wrong checksum. SC checks it.
- CI_LAB drops a datagram that is shorter than its header says, with an event.
  It cuts a longer one with no event.
- `apps/sc/config/default_sc_fcncode_values.h` of this cFS holds the names of
  another app. The function codes are in `apps/sc/fsw/inc/sc_fcncodes.h`.

## The how-to, done once with a clean installation

On 2026-12-29, for milestone M7, Claude did the page
[Connect a run to NASA cFS](../../user-manual/cfs.md) from its first line. The
clone of cFS was new. The app came from its built package, in an environment
and a home folder without anything else. The steps in the window were real
clicks.

| Step | Time |
|---|---|
| Get cFS with its submodules | 50 s |
| Build it | 200 s, while the app was compiled on the same computer |
| Connection tested, from the start of the app | 6 s |
| Connected in the run, after **Run** | 4 s |
| `SET_MODE` accepted | 0.2 s |
| The whole 15 minutes again without cFS | 22 s |

The connection answered in 10 ms, and the repeat had the same bits. Four
things were wrong, and are corrected:

- The package needed glibc 2.38 (CFS-71). Its own build refused it.
- The page did not ask for the reference data (CFS-70).
- `Ctrl+C` ended the run only at its end (CFS-72).
- The window said "Building the simulation" for the first 15 s of the run.

This is not yet the trial by a person (CFS-17).

## What the trial did not try

- **Windows, and cFS in WSL.** The message layer compiles with the GCC for
  Windows. The link is written for Linux.
- Two real computers, and a network with loss or delay.
- Another epoch or header layout.
- A flight software program of a user (SIL) with cFS.
- The apps HK and DS with messages of the run.

## Repeat it

You need Linux, GCC 13, Make, CMake, and Python with the app. cFS needs
`fs.mqueue.msg_max` at 1000 when it runs as root in a container.

```
git clone --recursive https://github.com/nasa/cFS /tmp/cFS
git -C /tmp/cFS checkout 015aaa342a14c4737b507d67cc16f94dc2cf5f68
git -C /tmp/cFS submodule update --init --recursive
python docs/developer/cfs-trial/cfs_tables.py /tmp/cFS
make -C /tmp/cFS native_std.prep
make -C /tmp/cFS native_std.install
```

Then, from `SpaceMissionStudio/`, in the app's Python environment:

```
pip install bsk-sdk==2.13.0 cmake ninja
cmake -S docs/developer/cfs-trial/cpp -B /tmp/cfs-trial -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/cfs-trial
export PYTHONPATH=/tmp/cfs-trial/python
python docs/developer/cfs-trial/trial.py --cfs /tmp/cFS/build-native_std/exe/cpu1
python docs/developer/cfs-trial/python_paths.py
```

Give a name such as `limits` at the end to run one part. For the probes, start
`./core-cpu1` in the folder `cpu1`, then use another terminal:

```
/tmp/cfs-trial/cfs_probe echo 150 20 64
/tmp/cfs-trial/cfs_probe time 1577923237 18
/tmp/cfs-trial/cfs_probe sequence 1577923237
```

The probe for SBN also needs a peer entry for processor 3 in the table of SBN,
and the flag `SBN_TASKS`.

cFS has the Apache 2.0 licence. This folder holds none of its files: the
script changes the schedule table in your own clone. The generated tables name
the types and macros of cFS and hold numbers.
