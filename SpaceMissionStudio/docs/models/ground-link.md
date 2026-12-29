# The ground link

A run can send its telemetry to a ground tool. This page describes the
packets, the events, the commands, the connection, the limits and the file
for the ground tool. [Command line](../user-manual/command-line.md#ground-link) has the
commands. The design is in
[A neutral ground link](../ground-link/GROUND_LINK_PLAN.md).

SpaceMissionStudio knows no ground tool. The packets are CCSDS space
packets (CCSDS 133.0-B). Their description is a file in XTCE 1.2, a
standard of the OMG and of CCSDS. Each tool that reads both can show a run
and send commands to it.

## The packets

Modules in C++ make the packets in the run (`cpp/ground_link`). They read
Basilisk's messages and change no result.

A packet exists only when the run has its part. A spacecraft without
wheels has no packet of wheels.

| APID | Packet | Values |
|---|---|---|
| `0x100` and up | One for each port of the flight software | All values of the port's message |
| `0x200` | `ORBIT_AND_ATTITUDE` | Position, velocity, attitude (MRPs), body rate |
| `0x201` | `WHEELS` | Speed and motor torque of each reaction wheel |
| `0x202` | `POWER` | Charge and capacity of the battery, net power, power of each solar array |
| `0x203` | `SUN` | Illumination (1 in full sunlight, 0 in the umbra), direction of the Sun in the body frame |
| `0x204` | `DATA_STORAGE` | Data in the memory, its capacity, net rate |
| `0x205` | `TANKS_AND_THRUSTERS` | Propellant and its change, thrust of each thruster |
| `0x206` | `CONTACTS` | For each ground station: visible or not, elevation, distance |
| `0x207` | `JOINTS` | Position and rate of each array drive and of each joint of an arm or a boom |
| `0x300` | `COMMAND_ANSWER` | The answer to a command |
| `0x301` | `EVENT` | Something that happened in the run: its kind, severity and part, whether it begins or ends, and a text |
| `0x302` | `LINK_STATUS` | How many packets went out and how many did not |

- **Names.** A value has the name `<packet>__<value>_<index>`, for example
  `WHEELS__speed_0`. The index starts at 0, as in the results. The
  description of the value names the part.
- **Units.** The units are SI units. The charge of the battery is in
  joules, and the data in the memory is in bits.
- **Quaternions.** A quaternion is `q1` to `q4` as Markley and Crassidis
  write it: the vector part first, the scalar last. Basilisk's messages have
  the scalar first, so a packet has another order than the message. The
  attitude of the spacecraft is in MRPs.
- **Ports.** The packets of the ports are those of the flight software
  export. Some flight software cannot be exported, for example a detumble.
  Then there are no packets of ports. The other packets exist.

### How often they go out

Each packet goes out once in each second of simulated time. An event and an
answer go out at once. A spacecraft can have other intervals in the scenario
file, in its block `ground_link`:

```json
"ground_link": {
  "interval_s": 10.0,
  "packets": [
    {"packet": "WHEELS", "interval_s": 0.0},
    {"packet": "SUN", "sent": false}
  ]
}
```

- `interval_s` is for each packet without its own entry. 0 sends a packet in
  each step.
- A packet with `sent` false does not go out, and the file for the ground
  tool does not have it. `EVENT` and `COMMAND_ANSWER` always go out.
- A name that the run does not have stops the run before its first step.
  `ground-link describe` lists the names.
- The block changes no result. The port and the switch are not in the file:
  they belong to the run. A scenario from another person never opens a port.

## The bytes of a packet

This is layout 2. Layout 1 is the one of the flight software export.

| Bytes | Content |
|---|---|
| 0 to 5 | The primary header of a space packet |
| 6 | `0x1F`: a CCSDS unsegmented time code follows, from 1958 in TAI |
| 7 to 13 | The time: 4 bytes of seconds, 3 bytes of the fraction |
| 14 to 21 | The simulation time in nanoseconds |
| 22 | 1 when the simulation has written all values of the packet, else 0 |
| 23 and up | The values, big-endian, without gaps |

**The description's identifier** is 32 bits of a SHA-256 hash of the
layout, the packets, the commands, the names, the kinds of number, the units
and the ranges. It is in the XTCE file. Two scenarios with the same packets
and commands have the same identifier.

## The time of a value

- The time code is TAI. It has a step of 60 ns. The simulation time after
  it is exact.
- The simulation counts in TDB. The packet adds the simulated seconds to
  the TAI time of the start. The two clocks differ by at most 3.4 ms.
- Some models run before the spacecraft moves in a step: the sunlight, the
  net power and the torque of the wheels. Their values are for the start of
  the step. The results give them the time of the start. The packet has the
  time of its step, so the two times differ by one step.

## The events

A run compares some values in each step. It sends an `EVENT` packet when one
gets into its range or out of it.

| Kind | Begins when | Severity |
|---|---|---|
| `ECLIPSE` | The illumination gets below 1 | Info |
| `CONTACT` | A ground station gets visible | Info |
| `THRUSTER` | A thruster starts to push | Info |
| `WHEEL_LIMIT` | A wheel gets to its largest speed | Warning |
| `BATTERY_LIMIT` | The charge gets below the lowest planned charge, or to 0 without a plan | Warning |

- An event has the time of its step. **Results › Events** finds the time
  between two steps after the run. So an event of the ground link is later
  by at most one step.
- A state that the run has from its first step is an event of that step.

## The commands

A run takes commands only when you allow it (`--ground-commands`). Without
this, the run answers each command with `COMMANDS_OFF`.

| Command | Arguments | What it does |
|---|---|---|
| `LINK_TEST` | None | Nothing. Its answer shows that the link works |
| `SET_WHEEL_AVAILABLE` | `WHEEL`, `AVAILABLE` (`NO` or `YES`) | Tells the flight software whether it may use a wheel. For flight software that reads this |
| `SET_DEVICE_POWER` | `DEVICE`, `STATE` (`OFF` or `ON`) | Switches an instrument or the transmitter. Its data and its power follow. Not for a device that a flown plan switches |
| Each command of the flight software program (`sil`) | Its numbers | What the program does with it |

- `SET_WHEEL_AVAILABLE` does not stop a wheel. A program in a SIL run does
  the flight software's work itself, so such a run does not have the command.
- The commands act on the simulation of a run only. They are not a way to
  command a real spacecraft.

### The bytes of a command

A command is a space packet of the type command with the APID `0x400`. The
XTCE file has all of this, and a ground tool makes the packet from it.

| Bytes | Content |
|---|---|
| 0 to 5 | The primary header of a space packet |
| 6 to 9 | The identifier of the description |
| 10 to 11 | The code of the command: its place in the list, from 1 |
| 12 and up | The arguments, big-endian: 1 byte for a choice, else a 64-bit float |

### The answer

The first module of each step takes the commands that have arrived. An
accepted command acts in this step. Its `COMMAND_ANSWER` has the time of the
step. A command that comes after the last step does nothing, and the run
tells how many did.

| Reason | Meaning |
|---|---|
| `NONE` | Accepted, and in force in this step |
| `NOT_A_COMMAND` | The header is not the one of a command |
| `UNKNOWN_COMMAND` | The run has no command with this code |
| `WRONG_LENGTH` | The number of bytes does not fit the arguments |
| `OUT_OF_RANGE` | An argument is out of its range or not a finite number. `bad_argument` tells which |
| `OTHER_DESCRIPTION` | The ground tool has the file of another scenario |
| `REFUSED_BY_THE_PROGRAM` | The flight software program refused it |
| `COMMANDS_OFF` | This run takes no commands |

### The commands of a flight software program

A program declares the names of its commands and how many numbers each takes.
`ground-link files --sil SPACECRAFT=PROGRAM` starts the program once, asks
for this list and ends the program. Its events come as `EVENT` packets of the
kind `PROGRAM`.

The numbers are `ARGUMENT_1`, `ARGUMENT_2` and so on. A table in the
scenario file gives them names, units and ranges:

```json
"ground_link": {
  "commands": [
    {"command": "torque", "arguments": [
      {"name": "MOTOR_TORQUE", "unit": "N*m", "minimum": -0.01, "maximum": 0.01}
    ]}
  ]
}
```

The run refuses a number out of its range. The program does not see it. A
table that does not fit the program stops the run before its first step.

### The record, and the same run again

The run writes each command into `ground_commands_<spacecraft>.txt` before
it acts:

```
294000000000 SET_WHEEL_AVAILABLE 2 2 0
539000000000 SET_WHEEL_AVAILABLE 2 2 1
```

A line has the time of the step in nanoseconds, the name, the count of the
arguments and the arguments with 17 digits.

- `--repeat-commands FILE` gives the same commands at the same steps, without
  a ground tool. The results are the same bits.
- A run with commands from the ground is not repeatable from its scenario
  alone. So the run's provenance has the name of the record, its SHA-256 and
  the count of the commands. A comparison of two runs shows a difference.
- A Monte Carlo batch, a sweep and a solve take no commands.

## The connection

The link works on this computer only (`127.0.0.1`).

- **TCP** is the default. The run listens on the port, and the ground tool
  connects. One ground tool has the connection at a time. It can connect
  again during the run. No packet is lost while it is connected.
- **UDP** sends the packets to the port. The run cannot see whether a
  ground tool is there. The sequence counts of the packets show a loss.
  Commands over UDP come to a second port.
- Each other spacecraft has the next port.
- The run waits before its first step for the ground tool (TCP). When none
  connects in time, the run stops with a message.
- A step waits when the ground tool reads more slowly than the run sends.
  After `send_limit_s` the run closes the connection and goes on.
- A long run has more than one segment. The connection, the counts and the
  time go on over all of them.

The telemetry reads the simulation and writes nothing into it. The results
of a run are the same bits with the link and without it, until a command
acts. A Monte Carlo batch, a sweep and a solve have no ground link.

## Files for a ground tool

`ground-link files` writes the XTCE file and a page of text for each
spacecraft. A tool that reads XTCE 1.2 needs no more. For two tools, `--tool`
also writes their own files:

| `--tool` | What it writes | Transport | Commands | Tested with |
|---|---|---|---|---|
| `yamcs` | A configuration folder for the Yamcs server, with a template for the instance of a run | TCP, UDP | Yes | Yamcs 5.14.3 |
| `ait` | The telemetry dictionary, the limits and the server configuration of AIT-Core | UDP | No | AIT-Core 3.1.2 |

- `next_steps.txt` in the folder says what to do with the files.
- Yamcs has one instance for each run, and each instance has its own
  archive. Two runs of a scenario have the same times, so they cannot share
  one. Stop the instance of a run before the next run.
- The files have full paths. Write them again when you move the folder.
- Write them again after a change to the scenario, too. The run refuses a
  command that was made with the files of another scenario
  (`OTHER_DESCRIPTION`).
- The app replaces its own files. It stops when a file is in the way that it
  did not write, or that you changed. `ground_link_files.json` lists its files.
- The app does not start a ground tool and has no part of one.
- Another tool can get a writer from a
  [plugin](../user-manual/plugins.md#write-the-files-of-a-ground-tool).

AIT-Core makes a command in a form of its own, which is no space packet. So
it shows a run and cannot command it.

## The limits

A ground tool shows an alarm when a value is outside its limits. The limits
come from the scenario. A limit that the scenario does not have is not made
up.

| Value | Warning | Critical | Source |
|---|---|---|---|
| Speed of a wheel | At `warning_fraction` of the largest speed | At the largest speed | The wheel |
| Data in the memory | At `warning_fraction` of the capacity | At the capacity | The memory |
| Charge of the battery | None | Below the lowest planned charge | `min_soc` of the operations inputs |
| Propellant | None | 0 kg | The empty tank |

| Parameter (`ground_link.*`) | Default | Unit | What it controls | Source |
|---|---|---|---|---|
| `warning_fraction` | 0.9 | [-] | The packets warn at this fraction of a wheel's largest speed and of the memory's capacity. | SpaceMissionStudio's own choice: 90 % leaves time to act and is not reached in quiet operation |
| `send_limit_s` | 5.0 | [s] | A step waits at most this long for a ground tool that reads more slowly than the run sends (TCP). Then the run closes the connection and goes on. | SpaceMissionStudio's own choice: long enough for a tool that is busy for a moment |

## How it is checked

- `tests/test_ground_link_description.py` makes the file of every template.
  It reads packets with the file alone and compares each value with the
  results of the run. All values are the same bits.
- `cpp/tests/test_ground_link_run.py` flies templates with a ground tool of
  the test on a socket. The results are the same bits as without the link.
  Every packet arrives. The events are those of the results.
- `cpp/tests/test_ground_commands.py` sends each command, and a command for
  each reason to refuse it. It repeats a run from its record, also a long
  run, a run with two spacecraft and one with a flight software program. The
  results are the same bits.
- `cpp/tests/test_ground_tools.py` starts Yamcs and AIT-Core with the files
  of their writers and nothing else. Yamcs has every packet of two runs in
  its archive (TCP), the values are those of the results, and its commands
  act. AIT decodes the same values.
- `cpp/tests/test_second_reader.py` reads the packets of every template with
  `space-packet-parser`, which other people wrote.
- The file is valid against the XTCE 1.2 schema for every template.

## Disclaimer

The packets and limits are for a simulation. They are not a specification
for a real spacecraft or a real ground segment. The app comes without any
warranty, as its licence says.
