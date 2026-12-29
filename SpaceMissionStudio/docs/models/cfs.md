# cFS on the Software Bus

A run can have the flight software of a spacecraft on the Software Bus of
[NASA cFS](https://github.com/nasa/cFS) (core Flight System). You build and
start the cFS yourself. Its apps then get the messages of the simulated
flight software, and they can command it.

This page has the exact definition: the messages, the commands, the time and
the errors. [The commands of the command line](../user-manual/command-line.md#a-run-on-the-software-bus-of-cfs)
start such a run.

**Not in this version:** files that configure the cFS, stored commands, the
window, and a flight software program of your own (SIL). They come later
([plan](../cfs/CFS_PLAN.md)).

## What the cFS needs

- It runs on this computer. The app sends to 127.0.0.1 only.
- It has the apps CI_LAB and TO_LAB, as the sample mission of cFS. CI_LAB
  takes messages at port 1234 and TO_LAB sends to port 2234.
- Its app SCH_LAB sends CI_LAB a wakeup each 10 ms. The sample mission has a
  slower schedule. Then a command can be up to 0.5 s late. The
  [trial](../developer/cfs-trial/README.md#the-briefs-tests-again) has the
  change and what it does.
- It has version 1 of the message IDs and the header of the sample mission.
- For a cFS in a container, Linux may allow too few messages in a queue.
  The cFS then stops at its start. `sysctl -w fs.mqueue.msg_max=1000` helps.

**CI_LAB has no password, and it listens on each network of the computer.**
Anybody on the network can command this cFS. Block its port in the firewall,
or use a computer without a network.

The app has no code of cFS and does not start it.

## The messages to cFS

A message has the header of cFS, then the data. The numbers after the header
have the byte order of the processor, as in each cFS app.

| Octets | Telemetry | Command |
|---|---|---|
| 0 to 5 | The CCSDS primary header, big-endian | The same |
| 6 to 11 | The time: 4 octets of seconds, 2 octets of 1/65536 s, big-endian | 6: the function code. 7: the checksum |
| 12 to 15 | 0 | The arguments start at octet 8 |
| 16 and up | The data | |

| ID | Message | When |
|---|---|---|
| `0x0A00` | `SMS_HK`: how many commands acted and how many did not, a heartbeat, the mode, on or off, the last command and its result | Once each second |
| `0x0A02` | `SMS_EVENT`: a number, a kind (2 for information, 3 for an error) and a text | For each command |
| `0x0A03` | `SMS_PARAMETER`: the number of a parameter, how many there are, and its value | After `DUMP_PARAMETERS` |
| `0x0A10` and up | One for each port of the flight software: its Basilisk message, as it is in the memory | Once in each second of the simulation |

- `cfs describe` lists the IDs of a scenario.
- `cpp/cfs/adapter.h` has the C structures of the first three. The
  [export of the flight software](../user-manual/flight-software-and-sil.md)
  has those of the ports.
- A message has 768 octets at most, because CI_LAB loses a larger one. A
  port with a larger message does not go to cFS. The report names it.
- Some flight software cannot be exported, for example a detumble. Its run
  has no ports. The other messages and the commands exist.
- **Quaternions** in a port have the order of the Basilisk message: the scalar
  first. The ground link has them in the order of Markley and Crassidis, the
  scalar last. A port is the memory of the message, so nothing changes it.

## The commands from cFS

A command has the ID `0x1A00`. Each app of cFS can send one to the Software
Bus. TO_LAB sends it on to the run.

| Code | Command | Arguments | What it does |
|---|---|---|---|
| 0 | `NOOP` | None | Answers with an event |
| 1 | `RESET_COUNTERS` | None | Sets the counters of `SMS_HK` to 0 |
| 2 | `RESET` | None | Resets each module of the flight software |
| 3 | `ENABLE` | None | The outputs reach the actuators, as at the start |
| 4 | `DISABLE` | None | The actuators get 0 |
| 5 | `SET_PARAMETER` | `uint32` number, `uint32` 0, `double` value | Changes a parameter of a module |
| 6 | `DUMP_PARAMETERS` | None | Sends one `SMS_PARAMETER` for each parameter |
| 7 | `SET_MODE` | `uint16` mode, `uint16` the mode that must be in force, or 65535 | Changes the attitude mode |
| 8 | `SET_WHEEL_AVAILABLE` | `uint16` wheel, `uint16` 0 or 1 | Tells the flight software if it can use a reaction wheel |
| 9 | `SET_DEVICE_POWER` | `uint16` device, `uint16` 0 or 1 | Switches an instrument or the transmitter |

- A command acts at the start of the first step after it arrived.
- Wheels, modes, devices and parameters count from 0.
- A command with a wrong header, checksum, code, length or number does not
  act. `SMS_EVENT` says why.
- Some modules read a parameter only at their reset. For those, send `RESET`
  after `SET_PARAMETER`.
- The conditions of the scenario change the modes too. With a cFS, a C++
  module does this work in place of the Python one, with the same results.

## The time

`time of cFS = TAI at the epoch of the scenario - epoch of the mission + time of the run`

The sample mission counts TAI from 1980-01-01. For a mission with another
epoch, use `mission_epoch` and `leap_seconds` of `CfsLink`
([Python API](../api.md)).

1. The app waits until the clock of cFS has its signal of 1 Hz. Before that,
   the clock of a new cFS jumps.
2. It sets the time of cFS with `SET_TIME`.
3. It asks 8 times for the time, and takes the quickest answer.
4. It corrects the difference once.
5. The first step starts when cFS shows the epoch of the scenario.

Then the run goes at real time. About each 10 s the app compares the clocks and
writes the difference into the report. It does not correct the time during a
run, because a jump can skip a stored command of cFS.

**A step can be late** when the computer has too much to do. The run
never leaves out a step. The report counts each step that starts more than
1 ms late.

With `--cfs-lockstep` the run does not wait for real time. Each step waits
for the message that you name, for at most 0.5 s.

## The results

- Without a command from cFS, a run has the same results as without cFS, bit
  for bit. So the link itself changes nothing.
- **A run with commands cannot be repeated exactly.** A command comes at real
  time, so the next run can get it at another step. The report lists each
  command with its time.
- The modules that send and receive are C++ (`cpp/cfs`). They call no Python
  function in a step.

## When something is wrong

| What happens | What the run does |
|---|---|
| No cFS answers at the start | It waits 5 s, then goes on without cFS |
| The cFS stops | It goes on. The report says how long cFS was silent |
| Another program has the port | It does not start, and names the port |
| The epoch of the scenario is before that of the mission | It does not start |
| A message from cFS is wrong | It counts the message and does not use it |

## Limits

- One spacecraft has its flight software on the bus.
- A run is one segment, so it can be as long as the longest single run
  ([The scenario file's limits](scenario-limits.md)).
- Commands come from cFS or from a [ground link](ground-link.md), not from
  both in one run.
- Windows is tested with a program in place of cFS, not with a cFS in WSL.

## How it is checked

- `cpp/tests/test_cfs_run.py` flies templates with a small program in place
  of cFS, on Linux and on Windows. It tests each command, each refusal, the
  messages and the time. The results are the same with the link and without.
- `cpp/tests/test_cfs_real.py` flies with a real cFS, of the commit that
  `cpp/tests/build_cfs.sh` names. Each message comes back from the bus with
  the same octets. A command through cFS acts. The run goes on when cFS is
  killed.
- `tests/test_no_python_in_timed_paths.py` lists the modules that may look at
  a clock.

## Sources and disclaimer

The headers, the checksum, the message IDs and the commands of cFE TIME, CI_LAB
and TO_LAB are those of NASA cFS (Apache License 2.0,
<https://github.com/nasa/cFS>, commit `015aaa34`). The code of the app was
written from its headers and documents, and has no part of it. NASA does not
endorse this app.

The link is for a simulation. It is not flight software. The app comes
without any warranty, as its licence says.
