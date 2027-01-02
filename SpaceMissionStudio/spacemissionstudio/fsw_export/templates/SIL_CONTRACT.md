# SIL transport contract, versions 1 to 3

How SpaceMissionStudio (the **simulation**) runs a flight software (the
**flight software**: this export's `fsw_host`, the adapter's
`fsw_adapter_host`, or any program that follows this document)
software-in-the-loop, one step at a time against the Basilisk dynamics.

This document is the contract. Two implementations follow it and are
tested against each other: `spacemissionstudio/sil/contract.py` and
`spacemissionstudio/sil/session.py` (simulation side), and
`generated/fsw_sil.c` with `generated/fsw_transport_socket.c` and
`generated/fsw_transport_pipe.c` (flight software side).

## 1 Roles and start-up

1. The simulation creates a listening endpoint, starts the flight
   software as `<program> sil <address>` with the session token in the
   environment variable `SMS_SIL_TOKEN`, and waits for it to connect.
2. The flight software connects to `<address>` and sends `HELLO`.
3. The simulation checks `HELLO` (section 4) and answers `HELLO_ACK`, or
   `ERROR` with the reason, then closes.
4. The simulation sends `RESET` once, then one `STEP` per simulation
   step. The flight software answers each with `RESET_ACK` or `OUTPUT`.
   In a version 3 session, `COMMAND` and `EVENT` come between them
   (section 10).
5. At the end the simulation sends `BYE`; the flight software answers
   `BYE` and exits with status 0.

The program is started directly (no shell), with exactly these two
arguments, in the folder that holds it.

## 2 Addresses and transport

| Address | Meaning | Platforms |
|---|---|---|
| `unix:<path>` | Unix-domain stream socket at `<path>` | Linux, macOS |
| `tcp:127.0.0.1:<port>` | TCP on the loopback interface | every platform (the default on Windows) |
| `pipe:<read>,<write>` | Two pipes that the program inherits: it reads the simulation's frames from the handle `<read>` and writes its own to `<write>` (decimal numbers: file descriptors on Linux and macOS, `HANDLE` values on Windows; never 0, 1 or 2) | every platform; programs whose export has `generated/fsw_transport_pipe.c` |

The simulation creates a Unix-domain socket in a new folder only its own
user can open (mode 0700; the socket itself mode 0600) and removes both at
the end. A TCP endpoint listens on 127.0.0.1 only; there, as everywhere,
the session token in `HELLO` is what tells the simulation that the
program it started is the one that connected.

With `pipe:` the program opens no socket, so the link needs no network.
The two handles are not standard input or output, so what the program
prints goes to its log and never into the frames. The program marks both
handles close-on-exec, so a program that it starts does not inherit the
link. On Linux and macOS it ignores `SIGPIPE`: a write after the
simulation has gone fails, and does not end the program. Only the
simulation chooses `pipe:`, for programs it knows can use it. A program
that it does not know (for example an export from an older version)
keeps `unix:` or `tcp:`.

The protocol needs a reliable, ordered byte stream and nothing else. A
serial line or a UDP link with its own framing can replace the socket:
on the flight-software side fill in an `FswTransport` (`generated/fsw_transport.h`:
`send`, `receive`, `close`) with your own functions; on the simulation
side implement `spacemissionstudio.sil.transport.Transport`. Make `close`
deliver what was sent before it: the socket transport ends its sending
side, reads until the simulation closes (at most 2 s), then closes, because
a socket closed with unread data can lose the last frame, such as the
`ERROR` sent just before the program exits.

## 3 Frames

All integers are little-endian. Every frame is a 28-byte header and a
payload:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic, the ASCII bytes `SMSL` |
| 4 | 2 | contract version: `1`, `2` or `3` |
| 6 | 2 | frame type (table below) |
| 8 | 4 | sequence number |
| 12 | 4 | payload length in bytes, at most 16 777 216 |
| 16 | 8 | simulation time [ns] |
| 24 | 4 | CRC-32 of the payload (IEEE 802.3, as `zlib.crc32`; 0 for an empty payload) |

| Type | Name | From | Payload |
|---|---|---|---|
| 1 | `HELLO` | flight software | section 4 |
| 2 | `HELLO_ACK` | simulation | empty |
| 3 | `RESET` | simulation | input block (section 5) |
| 4 | `RESET_ACK` | flight software | empty |
| 5 | `STEP` | simulation | input block |
| 6 | `OUTPUT` | flight software | section 6 |
| 7 | `ERROR` | either | UTF-8 text, the reason |
| 8 | `BYE` | simulation, then flight software | empty |
| 9 | `COMMAND` | simulation | section 10, version 3 only |
| 10 | `COMMAND_ACK` | flight software | section 10, version 3 only |
| 11 | `EVENT` | flight software | section 10, version 3 only |

**Sequence numbers.** Each side numbers the frames it starts from 0 up,
by one. A reply (`HELLO_ACK`, `RESET_ACK`, `OUTPUT`, `COMMAND_ACK`, the
flight software's `BYE`) carries the sequence number and the time of the
frame it answers.

**Errors.** A receiver that finds a wrong magic, an unknown version or
type, a length over the limit, a failing CRC, a payload of the wrong size
or a frame it does not expect at that point sends `ERROR` with the reason
and closes the link. Either side may send `ERROR` at any time, for
instance when a flight-software module reports an error; the other side
reports the text and closes. There is no recovery inside a session.

**Versions.** The flight software chooses the version. It is 1, or 2 when
one of its ports has a variable length (section 9), or 3 when it takes
commands or reports events (section 10). Its `HELLO` carries that
version, and from then on every frame of the session, both ways, carries
the same one. A receiver refuses any other version with `ERROR`. A
simulation that speaks versions 1 to 3 runs every version 1 and 2 program
as before.

## 4 HELLO and the port check

| Size | Field |
|---|---|
| 32 | session token, the ASCII value of `SMS_SIL_TOKEN` |
| 2 | name length *n* |
| *n* | the flight software's name, UTF-8 (shown to the user) |
| 64 | configuration digest, hex: the SpaceMissionStudio configuration hash the flight software was exported with, or 64 `0` |
| 8 | step [ns] the flight software runs at |
| 4, 4, 4 | number of input, output and telemetry ports |
| per port | 1 + name, 1 + message type (each a length byte, then UTF-8), 4 payload size [bytes], 16 layout hash (hex) |

Ports come in this order: inputs, outputs, telemetry, each in the order
of the export's ICD.

The simulation answers `HELLO_ACK` only when:

- the token is the one it gave this process;
- the step equals the simulation's flight-software step;
- the input, output and telemetry ports have the same names, in the same
  order, with the same message types, payload sizes and layout hashes as
  the spacecraft's own flight software in this scenario. After these
  input ports, a program can list sensors of the spacecraft as further
  inputs: star trackers, IMUs, coarse Sun sensors, magnetometers and the
  position of the navigation. It lists those that it reads, in the order
  that it likes. A sensor that the spacecraft does not have is an
  `ERROR`. A program without them stays as it is.

The layout hash (`spacemissionstudio.fsw_export.model.layout_hash`)
identifies a payload type together with its exact binary layout: field
names, offsets, element types and array shapes. Matching hashes mean the
payload bytes can be copied as they are. Otherwise the answer is `ERROR`
naming every mismatch.

A configuration digest different from the scenario's is not an error. The
simulation shows it, because the flight software then runs with other
parameters than the simulation's own modules.

## 5 RESET, STEP and the input block

The input block holds, for each input port in `HELLO` order, a written
flag (1 byte, `0` or `1`) and then the payload (the port's size in bytes;
zeros when the flag is 0).

- `RESET` (time: the reset time) carries the inputs as they stood when
  the simulation had reset every model. The flight software writes the
  ports whose flag is 1, then resets. A second `RESET` starts the flight
  software over.
- `STEP` (time: the step's time) carries the inputs of this step, as the
  simulation's own flight-software modules read them, and the sensors
  that the program listed. The flight
  software writes the ports whose flag is 1, runs one step and answers
  `OUTPUT`.

## 6 OUTPUT

| Size | Field |
|---|---|
| 8 | the flight software's own execution time for this step [ns], from a monotonic clock |
| ... | the output block: output ports then telemetry ports, each a written flag and the payload, as in section 5 |

Latency is the same step: the simulation applies a step's outputs to the
actuators in that same step, where its own last flight-software module
runs (see "Timing" in the export's ICD).

## 7 What the simulation does with the outputs

- **Outputs** (actuator commands) replace the simulation's own commands,
  so the external flight software flies the spacecraft. An output whose
  flag is 0 leaves the previous command in place (zeros before the first).
- **Telemetry** is only compared.
- The spacecraft's own flight-software modules keep running on the same
  inputs (the reference). Every output and telemetry value is compared
  with them each step: residual = external - reference.

## 8 Deadlines and timeouts

- **Handshake timeout** (default 30 s): the program must connect and
  send `HELLO` within this time.
- **Step deadline** (optional, off by default): an `OUTPUT` that arrives
  later counts as a dropped step. The previous commands stay in place,
  and the late `OUTPUT`, recognised by its sequence number, is discarded
  when it arrives. The simulation reads while it sends, so a flight
  software whose writes of late `OUTPUT`s fill the link never waits on
  the simulation: a plain blocking write is enough.
- **Step timeout** (default 10 s): no answer at all within this time
  ends the run with an error. So do an exited program, a closed link and
  any `ERROR`.

The simulation stops the program at the end of the run, and kills it if
it has not exited 5 s after `BYE`.

## 9 Version 2: variable-length ports

Version 2 adds ports whose payload length changes from step to step, such
as the bytes of a bus frame (firmware-in-the-loop slice FIL-43). Every
rule of version 1 stays, with three changes:

- In `HELLO`, each port has one more byte after its layout hash: its
  flags. Bit 0 set means the port is variable. The payload size is then
  the largest payload the port carries.
- In an input or output block, a written variable port carries a uint32
  length and then that many bytes, at most the port's size. When its flag
  is 0, nothing follows the flag.
- The port check also compares the flags. A simulation whose port is
  variable refuses a version 1 `HELLO`.

In the generated harness, a variable port has `variable` 1 in its
`FswPort` row. Its `write` gets a uint32 length and then the port's size
in bytes, zeros after the payload. Its `read` fills the same layout.

## 10 Version 3: commands and events

Version 3 adds messages from the simulation to the flight software and
back that belong to no port. An example is a mode change and the note
that it happened. Every rule of version 2 stays, with these additions.

**`HELLO`** ends with the commands the flight software takes:

| Size | Field |
|---|---|
| 2 | number of commands, at most 1024 |
| per command | 1 + name (a length byte, then UTF-8), 1 how many numbers it needs (at most 16), 1 + description |

A flight software that only reports events gives no commands. The
simulation checks its own commands against this list before the first
step.

**`COMMAND`** comes between two answers: after `RESET_ACK` or `OUTPUT`,
and before the `STEP` it is due at. It carries that step's time.

| Size | Field |
|---|---|
| 1 + *n* | the command's name |
| 1 | how many numbers follow |
| 8 each | the numbers, as doubles |

The flight software runs the command and answers **`COMMAND_ACK`** before
it reads the next frame. The answer is one byte (0 taken, 1 refused) and
a UTF-8 text for the user, which may be empty. A refused command does not
end the run. The step timeout (section 8) holds for the answer.

**`EVENT`** is not answered. The flight software may send it whenever it
owes an answer, before that answer. Its header carries the simulation
time of the event and a sequence number of the flight software's own.

| Size | Field |
|---|---|
| 1 | severity: 0 debug, 1 info, 2 warning, 3 error |
| 1 + *n* | the event's name |
| the rest | UTF-8 text, at most 2000 bytes are kept |

The simulation keeps the first 10 000 events of a run and counts the
rest. An `EVENT` changes nothing in the run.
