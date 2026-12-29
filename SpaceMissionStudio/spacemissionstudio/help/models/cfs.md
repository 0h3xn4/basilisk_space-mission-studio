# cFS on the Software Bus

A run can have the flight software of a spacecraft on the Software Bus of
[NASA cFS](https://github.com/nasa/cFS) (core Flight System). You build and
start the cFS yourself. Its apps then get the messages of the simulated
flight software, and they can command it.

This page has the exact definition: the messages, the commands, the time and
the errors. [Connect a run to NASA cFS](../user-manual/cfs.md) has the steps,
in the app and on the
[command line](../user-manual/command-line.md#a-run-on-the-software-bus-of-cfs).

**Not in this version:** stored commands. They come later
([plan](../cfs/CFS_PLAN.md)).

## Files for the cFS

`cfs files SCENARIO.json --out FOLDER` writes what a cFS and a ground tool
need for this scenario. Template 56 is a scenario made for it. Start with
`README.txt`: it has the steps from `git clone` to the run, as commands.

| File | For what |
|---|---|
| `tables/sch_lab_entry.txt` | One command that changes the schedule table of the sample mission: CI_LAB reads each 10 ms, and all other apps keep their rate |
| `inc/sms_msgids.h` | The message IDs, the function codes, and the numbers of the modes, wheels, devices and parameters, for the C code of an app |
| `inc/sms_msgs.h` | Each message and command as a C structure. The compiler checks the place of each field |
| `sms_cfs.xtce.xml` | The messages in XTCE 1.2, for a ground tool that gets a copy (`--cfs-copy PORT`) |
| `commands.csv`, `parameters.csv` | The commands with their arguments, units and ranges, and the parameters with their values |
| `SOURCES.md` | For each entry, the field of the scenario that it comes from |

- You need the change of the schedule for a run. The headers are for an app
  of your own only.
- Write the files again after a change to the scenario. The command replaces
  its own files. It stops before a file that you changed.
- XTCE has no name for the checksum of a cFS command, so the commands are
  in `commands.csv` only.

## The settings in the scenario file

A spacecraft can have a block `cfs`. Leave it out for the sample mission of
cFS. Each field is optional.

```json
"cfs": {
  "interval_s": 1.0,
  "telemetry_base": "0x0A00",
  "command_base": "0x1A00",
  "mission": {"epoch": "1980-01-01T00:00:00", "time_scale": "TAI", "leap_seconds": 37},
  "messages": [{"message": "simpleNav_attOutMsg", "id": "0x0A42", "interval_s": 0.1, "sent": true}]
}
```

| Field | Meaning |
|---|---|
| `interval_s` | Time of the simulation between two messages of a port [s]. 0 is each step |
| `telemetry_base` | The ID of `SMS_HK`. The other messages count from it. It ends with `00` |
| `command_base` | The ID of the commands. It ends with `00` |
| `mission` | The time settings of your cFS: the date at which its clock was 0 (`epoch`), the time that it counts (`TAI` or `UTC`), and TAI minus UTC [s] |
| `messages` | The ports that differ: another ID, another interval, or `"sent": false` |

`cfs describe` lists the names of the ports. The settings change no result.
The address of the cFS is not in the file, so a scenario from another person
never opens a connection.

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
| `0x0A02` | `SMS_EVENT`: a number, a kind (1 for debug, 2 for information, 3 for an error) and a text | For each command, a new mode, and each event of [your own program](#a-flight-software-program-of-your-own) |
| `0x0A03` | `SMS_PARAMETER`: the number of a parameter, how many there are, and its value | After `DUMP_PARAMETERS` |
| `0x0A10` and up | One for each port of the flight software: its Basilisk message, as it is in the memory | Once in each second of the simulation, or as the scenario says |

- `cfs describe` lists the IDs of a scenario.
- `sms_msgs.h` has them as C structures ([above](#files-for-the-cfs)).
- A message has 768 octets at most, because CI_LAB loses a larger one. A
  port with a larger message does not go to cFS. The report names it.
- Some flight software cannot be exported, for example a detumble. Its run
  has no ports. The other messages and the commands exist.
- **Quaternions** in a port have the order of the Basilisk message: the scalar
  first. The ground link has them in the order of Markley and Crassidis, the
  scalar last. A port is the memory of the message, so nothing changes it.

## The commands from cFS

A command has the ID `0x1A00`, or that of the scenario. Each app of cFS can send one to the Software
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

## A flight software program of your own

A run of `sil` can have a cFS too. Your program is then the flight software,
and cFS sees what your program writes.

- The commands that your program declares have the function codes 32, 33 and
  so on, in the order of the declaration. Each argument is a `double`.
- A command goes to the program in the step in which it arrived. `SMS_EVENT`
  has the answer of the program: accepted, or refused by the program.
- The events that your program reports go to cFS as `SMS_EVENT`. cFS has no
  kind for a warning, so its text starts with "warning:".
- `RESET` starts your program again: it gets a second `RESET` with the inputs
  of this step. `DISABLE`, `ENABLE` and `SET_DEVICE_POWER` act as above.
- `SET_PARAMETER`, `SET_MODE` and `SET_WHEEL_AVAILABLE` are refused. They are
  for the modules of Basilisk. In this run those modules only show what your
  program should do.
- `cfs describe` and `cfs files` with `--sil PROGRAM` start your program, ask
  for its commands, and end it.
- The inputs that `--trace-dir` records do not have a `RESET` from cFS. The
  report says so when there was one.

The program needs no change and no part of cFS. The app talks to it as in
each [run in the loop](../user-manual/flight-software-and-sil.md).

## The time

`time of cFS = TAI at the epoch of the scenario - epoch of the mission + time of the run`

The sample mission counts TAI from 1980-01-01. Set another epoch
with `mission` ([The settings](#the-settings-in-the-scenario-file)).

1. The app waits until the clock of cFS has its signal of 1 Hz. Before that,
   the clock of a new cFS jumps.
2. It sets the time of cFS with `SET_TIME`.
3. It asks 8 times for the time, and takes the quickest answer.
4. It corrects the difference once.
5. The first step starts when cFS shows the epoch of the scenario.

Then the run goes at real time. About each 10 s the app compares the clocks and
writes the difference into the report. It does not correct the time during a
run, because a jump can skip a stored command of cFS.

In a run of one hour the clocks stayed within 0.2 ms, but for two jumps. cFS
counts its time in ticks of 10 ms, and each jump was two ticks. On Linux it loses a tick when
the computer has too much to do. Its clock is then late until the next run
sets it.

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
- In the app, a single run and a run in the loop (SIL) can have cFS. The run is in a process of its
  own, so the window does not hold it up. The live 3D View cannot follow it.
- A run is one segment, so it can be as long as the longest single run
  ([The scenario file's limits](scenario-limits.md)).
- Commands come from cFS or from a [ground link](ground-link.md), not from
  both in one run.
- Windows is tested with a program in place of cFS, not with a cFS in WSL.

## How it is checked

- `cpp/tests/test_cfs_run.py` flies templates with a small program in place
  of cFS, on Linux and on Windows. It tests each command, each refusal, the
  messages and the time. The results are the same with the link and without.
- `tests/test_cfs_files.py` compiles the headers for several templates, so
  the compiler finds each field where the run has it. A reader of XTCE by
  others, `space_packet_parser`, reads each value of the XTCE file
  (`cpp/tests/test_second_reader.py`).
- `cpp/tests/test_cfs_real.py` compiles the headers with those of the real
  cFS, and changes its real schedule table. It flies with a real cFS, of the commit that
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
