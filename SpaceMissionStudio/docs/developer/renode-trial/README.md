# Trial: firmware on a processor that Renode emulates

Slice SW-23 of the December 2026 flight software review asked one
question: can firmware for the real processor fly in the app's bench? A
trial, not a feature: the app does not use this folder.

**Answer: yes, with no change to the app or to the firmware.** The wheel
reference firmware, built for a Cortex-M4, ran 20 s of the wheel bench in
[Renode](https://renode.io) 1.16.1. Each of its 36 computed series is the
same as in the build for the computer, bit for bit.

## How it works

The bench starts `renode_host.py` as it starts any firmware program. This
script starts Renode with the board of `board.repl`, and passes the bytes
of the SIL contract on to the board's serial port.

| File | What it is |
|---|---|
| `target_main.c` | The board's start-up code, the contract's three transport functions over the serial port, and a clock |
| `board.repl`, `link.ld` | The board: a Cortex-M4 with its FPU at 100 MHz, 512 kB of flash, 256 kB of RAM, two serial ports |
| `renode_host.py` | The program that the bench starts |
| `generate.py`, `Makefile` | The build of the board's program |
| `compare.py` | The two runs and their comparison |

The firmware, its glue and the protocol (`fsw_sil.c`) are the files of the
app's own build. The program takes 19.5 kB of flash. Its RAM is mostly the
64 kB receive buffer.

## What the trial measured

20 s at 100 Hz (2001 steps) on a cloud computer with 4 cores:

| | On the computer | In Renode |
|---|---|---|
| Computed series that differ | - | 0 of 36 |
| Time for the case | 1.2 s | 8.9 s, of which about 2.5 s is Renode's start |
| Answer to a step, median | 0.09 ms | 2 ms |
| Step time, median | 0.04 µs | 3.19 µs |

- **The step times in Renode repeat exactly.** Two runs gave the same
  2001 values. Renode counts instructions: 3.19 µs is 319 instructions at
  its setting of 100 million per second. It does not model the wait states
  of the flash, so a real board is slower.
- **The floating-point results agree** because both builds turn off
  `-ffp-contract`. With it, the Cortex-M4 can round differently.

## What the trial found

- A serial port drops the bytes that arrive before the firmware turns it
  on, and a board has no end of a program. A second serial port says
  "ready" and "done".
- A board has no environment variables. The session token goes over the
  serial port before the protocol starts.
- The app's process guard gives a firmware program no network. Renode
  offers its serial ports as sockets, so it needs the network. The app
  has no setting for this, so a firmware project cannot use Renode from
  the window today.

## What the trial did not try

- Drivers. The bench calls the firmware's functions, so no timer, PWM or
  ADC of the board takes part.
- A core without an FPU, another processor, or another device than a
  wheel.
- Windows and macOS.

## Recommendation

Keep "not a target emulator" as a non-goal of the app
([design, section 3.2](../firmware-in-the-loop-design.md#32-non-goals)).
The build for the computer gives the same values faster.

An emulated board adds two things: faults that only the target has (word
size, stack, memory), and a step time that repeats. If a project needs
them, one change opens the way: a setting in a firmware project that
allows the local network for its program. The user must agree to it on the
computer, as for its own build commands (decision OBC-1).

## Repeat it

You need `arm-none-eabi-gcc` with newlib, `make`, and Renode. From
`SpaceMissionStudio/`, in the app's Python environment:

```
make -C docs/developer/renode-trial
python docs/developer/renode-trial/compare.py --renode /path/to/renode --seconds 20
```

The trial built Renode from the tag `v1.16.1` of its repository, with
`./build.sh --no-gui` and the .NET 8 SDK. Renode has the MIT licence. This
folder holds none of its files.
