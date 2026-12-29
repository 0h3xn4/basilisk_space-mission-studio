# cFS on the Software Bus

A run can have the flight software of a spacecraft on the Software Bus of
[NASA cFS](https://github.com/nasa/cFS) (core Flight System). You build and
start the cFS yourself. Its apps then get the messages of the simulated
flight software, and they can command it.

This page has the exact definition: the messages, the commands, the time and
the errors. [Connect a run to NASA cFS](../user-manual/cfs.md) has the steps,
in the app and on the
[command line](../user-manual/command-line.md#a-run-on-the-software-bus-of-cfs).

## Files for the cFS

`cfs files SCENARIO.json --out FOLDER` writes what a cFS and a ground tool
need for this scenario. Template 56 is a scenario made for it. Start with
`README.txt`: it has the steps from `git clone` to the run, as commands.
`--plan PLAN.json` adds the [commands of a plan](#a-plan-as-stored-commands).

| File | For what |
|---|---|
| `tables/sch_lab_entry.txt` | One command that changes the schedule table of the sample mission: CI_LAB reads each 10 ms, and all other apps keep their rate |
| `tables/sc_ats1.c`, `tables/sc_ats2_test.c` | The commands of a plan for the app SC (Stored Command). The second is there only when one is not enough |
| `tables/lc_def_wdt.c`, `tables/lc_def_adt.c`, `tables/sc_rts001.c` and up | The [mode changes](#mode-changes-as-limits) for the apps LC (Limit Checker) and SC |
| `tables/hk_ds_entries.txt` | Entries for the tables of HK (Housekeeping) and DS (Data Storage), if you use these apps |
| `inc/sms_msgids.h` | The message IDs, the function codes, and the numbers of the modes, wheels, devices and parameters, for the C code of an app |
| `inc/sms_msgs.h` | Each message and command as a C structure. The compiler checks the place of each field |
| `sms_cfs.xtce.xml` | The messages in XTCE 1.2, for a ground tool that gets a copy (`--cfs-copy PORT`) |
| `commands.csv`, `parameters.csv` | The commands with their arguments, units and ranges, and the parameters with their values |
| `SOURCES.md` | For each entry, the field of the scenario that it comes from |

- You need the change of the schedule for a run. The headers are for an app
  of your own only.
- The tables of SC and LC take the place of the examples in
  `sample_defs/tables`. Each entry has a comment with the field of the
  scenario or the activity of the plan. The build of cFS checks them.
- Write the files again after a change to the scenario. The command replaces
  its own files, and removes those that the scenario does not need any more.
  It stops before a file that you changed.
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
  "messages": [{"message": "simpleNav_attOutMsg", "id": "0x0A42", "interval_s": 0.1, "sent": true}],
  "limits": {"decided_by": "app", "sample_s": 1.0, "sequences": 4}
}
```

| Field | Meaning |
|---|---|
| `interval_s` | Time of the simulation between two messages of a port [s]. 0 is each step |
| `telemetry_base` | The ID of `SMS_HK`. The other messages count from it. It ends with `00` |
| `command_base` | The ID of the commands. It ends with `00` |
| `mission` | The time settings of your cFS: the date at which its clock was 0 (`epoch`), the time that it counts (`TAI` or `UTC`), and TAI minus UTC [s] |
| `messages` | The ports that differ: another ID, another interval, or `"sent": false` |
| `limits` | Who decides the [mode changes](#mode-changes-as-limits): `app` or `cfs`. How often LC looks at them [s]. How many relative sequences your cFS has (`SC_NUMBER_OF_RTS`) |

`cfs describe` lists the names of the ports. The settings change no result,
with one exception: `decided_by`.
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
| `0x0A01` | `SMS_MONITOR`: what the mode changes look at, 7 numbers of 32 bits, and the mode | Each `sample_s`, in a run with modes |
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

## A plan as stored commands

The app SC (Stored Command) of cFS can hold the
[command schedule of a plan](../user-manual/operations.md) and fly it.
`cfs files --plan` writes it as an absolute time sequence.

| Request of the plan | Command |
|---|---|
| `SET_POINTING` | `SET_MODE`, with the mode that has the name of the target, the station or the pointing. If none has, the mode that points in the same way |
| `INSTRUMENT_ON`, `INSTRUMENT_OFF`, `TRANSMITTER_ON`, `TRANSMITTER_OFF` | `SET_DEVICE_POWER` |
| `LOAD_ON`, `LOAD_OFF`, `MANEUVER` | None. The flight software has no command for them |

- SC knows whole seconds. A command between two of them goes with the later
  one. `SOURCES.md` has the difference for each command.
- `SOURCES.md` also lists each request that has no command, with the reason.
- SC sends 8 commands in a second at most. The others come a second later.
- A sequence holds 800 commands. The rest goes into the second sequence, and
  the first one starts it. A plan with more than 1600 commands is refused.
- SC starts nothing by itself. `run --cfs-plan` loads, checks and activates
  the tables, then starts the sequence with the run. `cfs start-plan` does the
  same during a run, and SC leaves out the commands that are past.
- SC acts once each second. The run starts 0.05 s before such a moment, so the
  first step after a second's start usually has the command.
- At the end, the run stops the sequence that it started.

## Mode changes as limits

The [mode changes of the flight software](flight-software-and-navigation.md#the-pointing-modes) can be limits
of the app LC (Limit Checker). The files for cFS have them always. LC decides
only with `"decided_by": "cfs"`.

| Mode change | In cFS |
|---|---|
| `signal`, `test`, `value` | A watchpoint of LC on a number of `SMS_MONITOR` |
| `from_mode` | A second watchpoint, on the mode. LC takes both together |
| `hold_s` | How many looks in a row must find it: `hold_s` divided by `sample_s`, rounded up, plus 1 |
| `to_mode` | A relative sequence of SC, which sends `SET_MODE` |

- A change from any mode becomes one limit for each mode that it can start
  from. Each limit needs a relative sequence, and the sample mission has 4.
  For more, set `SC_NUMBER_OF_RTS` in your cFS and `sequences` in the
  scenario.
- LC looks when the run tells it to, right after each `SMS_MONITOR`. So the
  looks follow the time of the simulation, not a clock.
- LC compares numbers of 32 bits. `SOURCES.md` has the value that it takes.
- **LC decides at its first look after the moment when the app would decide.**
  SC then sends `SET_MODE` at its next wake-up, less than 1.1 s later. In the
  tests it was in the same step of 0.1 s.
- `SET_MODE` carries the mode that it starts from. When two changes come at
  once, the first one of the list acts and the other one is refused.

Such a run needs a cFS. Without one, or with a cFS that has no LC, it does
not start. The app computes for each change when it would have made it, and
**Results › cFS** compares the two. When your cFS has the tables of an older
scenario, the report says which change is missing.

## HK and DS

`tables/hk_ds_entries.txt` has one entry for the app HK (Housekeeping) and one
for each message for the app DS (Data Storage). HK puts the state of the link
into the combined packet of the sample mission. DS writes the messages into
its files. Add them to the tables of these apps by hand: they have the entries of your
other apps too. A run needs neither.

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
- A command comes at real time, so the next run with cFS can get it at another
  step. The report lists each command with its time. The
  [record](#the-record-and-a-repeat-without-cfs) gives the same run again.
- The modules that send and receive are C++ (`cpp/cfs`). They call no Python
  function in a step.

## The record, and a repeat without cFS

A run writes two text files into its folder:

- `cfs_messages.txt`: each message in both directions, in a line of its own.
- `cfs_commands.txt`: each command to the run, with its time in ns and its
  result, for you to read.

| Column of `cfs_messages.txt` | What it is |
|---|---|
| 1 | The time of the run [ns] |
| 2 | `>`: to cFS. `<`: from cFS, there before the models of this step. `+`: from cFS after them, so the next step acts on it. `=`: the clock of the run starts |
| 3 | The clock of the computer [ns]. Only differences have a meaning |
| 4 | The octets. The first two are the message ID |

The lines that start with `#` have the version of cFS and some hashes. The
hashes are of the scenario, and of the lists behind the numbers of the
commands. A run of `sil` writes the files only with `--trace-dir`.

`run --repeat-commands cfs_messages.txt` and **Repeat without cFS** repeat a
run from this file.

| A repeat | |
|---|---|
| gives | The same results, bit for bit, with the same scenario. The same commands, events and mode changes |
| needs | No cFS and no port. It does not wait for real time |
| cannot | Show what cFS would do in another scenario, take new commands, or measure the timing again |

- **Another value in the scenario:** the run goes on, and the report says that
  cFS did not see the change.
- **Other messages, parameters, modes, wheels or devices:** the run does not
  start. A command names them by number, and the number would mean another
  one.
- **A longer run:** it goes on without commands after the end of the record.
- **A shorter run:** the report says how many messages are left.
- A thread of its own writes the file, so no step waits for the disk. A run
  that is killed loses the last 0.2 s at most.
- An hour of template 56 takes about 25 MB. With each message in each step of
  0.1 s, template 07 takes about 100 MB.

## When something is wrong

| What happens | What the run does |
|---|---|
| No cFS answers at the start | It waits 5 s, then goes on without cFS |
| No cFS answers, and it has to decide the mode changes or fly the plan | It does not start |
| cFS cannot load the plan, or LC does not answer | It does not start, and gives the words of cFS |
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
- `tests/test_cfs_stored.py` compiles the tables of SC and LC, and compares
  their numbers with the plan and the scenario.
- `tests/test_cfs_files.py` compiles the headers for several templates, so
  the compiler finds each field where the run has it. A reader of XTCE by
  others, `space_packet_parser`, reads each value of the XTCE file
  (`cpp/tests/test_second_reader.py`).
- `cpp/tests/test_cfs_real.py` compiles the headers with those of the real
  cFS, and changes its real schedule table. It flies with a real cFS, of the
  commit that `cpp/tests/build_cfs.sh` names. Each message comes back from
  the bus with the same octets. A command through cFS acts. The run goes on
  when cFS is killed.
- The same tests build the tables of SC and LC with the tools of cFS. LC then
  finds each mode change in the sample of the app, and SC flies a plan.
  A repeat of each of these runs from its record gives the same bits.
- `cpp/tests/test_cfs_run.py` repeats a run with 28 commands 20 times. Each
  repeat has the same bits.
- `tests/test_no_python_in_timed_paths.py` lists the modules that may look at
  a clock.

## Sources and disclaimer

The headers, the checksum, the message IDs, the tables and the commands are
those of NASA cFS (Apache License 2.0, <https://github.com/nasa/cFS>, commit
`015aaa34`). They belong to cFE TIME, cFE TBL, CI_LAB, TO_LAB, SC, LC, HK and
DS. The code of the app was
written from its headers and documents, and has no part of it. NASA does not
endorse this app.

The link is for a simulation. It is not flight software. The app comes
without any warranty, as its licence says.
