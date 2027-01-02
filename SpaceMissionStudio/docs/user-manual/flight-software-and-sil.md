# Export the flight software, or test your own in the loop

Export a spacecraft's attitude flight software as a C project. Or fly
the simulation with a flight-software program of your own (software in
the loop, SIL).

To start from a complete flight software in C that the app writes for
your spacecraft, see
[Write your flight software in C](flight-software-in-c.md).

## Choose the modules and pointing modes

By default, a spacecraft flies the app's own chain. **Software › Modules
and modes** changes it:

- **Modules** adds modules of Basilisk's flight software, such as a
  steering law with a rate servo, or a filter on the torque.
- **Further pointing modes** and **Changes of mode** switch the pointing
  during the run. For example, the spacecraft goes to Sun pointing when
  the battery is below 30 %.

Pick the spacecraft, edit the tables and select **Apply**. The export and
SIL below take the modules, but not further pointing modes. **More
detail:** User Manual chapter 16,
[Choosing modules and pointing modes](../../USER_MANUAL.md#choosing-modules-and-pointing-modes).

![Software › Modules and modes for template 07: a steering law with its rate servo, a safe mode that points at the Sun, and the change to it when the body rate stays above 2 deg/s for 30 s](../images/modules_and_modes.png)

## Export the flight software

**Before you start:** the spacecraft needs an **FSW mode**
([Attitude and hardware](attitude-and-hardware.md)). To build the
result, you need a C compiler. The Python starter needs none. CMake is
needed only to build in a terminal.

1. Click **Software** on the navigation rail, then **Projects** in its
   list (or **Tools › Flight Software**).
   You should see one card for each spacecraft.
2. On the card of the spacecraft, click **Export...**.
3. Choose an empty folder.
4. Click **Build** on the card (`Ctrl+B`).
   The app builds the programs with the compiler of **Settings ›
   Firmware**. You should see the programs, the compiler and each
   warning on the card.
5. Or build and test the project in a terminal:

   ```sh
   cmake -S <folder> -B <folder>/build
   cmake --build <folder>/build
   ctest --test-dir <folder>/build
   ```

![Software › Projects for template 07: one card per spacecraft with its export status and the Open folder, Build and Export... buttons](../images/flight_software_tab.png)

The folder holds:

- the C modules of Basilisk 2.13.0, not changed;
- the configuration that the app makes from your scenario;
- a scheduler and a host program;
- unit tests and a replay of a recorded run;
- a starter for flight software of your own in C (`adapter/`), Python
  (`python/`) and C++ (`cpp/`);
- `ICD.md`, which lists every message, with `icd.json` for scripts and
  `icd.xtce.xml` (XTCE 1.2) for ground software;
- `TRACEABILITY.md`, from each GUI field to its line of C source.

After the export, the card tells whether the export still agrees with
the scenario:

| Badge | Meaning |
|---|---|
| **Up to date** | The export agrees with the flight-software settings of the scenario |
| **Stale** | A setting changed after the export. The card names the setting |
| **Changed on disk** | A file in the folder changed |
| **Folder missing** | The folder is not there |

The export does not include:

- comms pointing (the export refuses it and gives the reason);
- the station keeping, phasing, formation control and data-handling
  logic. They run in Python in the app.

## Fly the flight software in the loop

1. Export and build the project (above).
   The program is `fsw_host`: the form finds it after **Build**, or in
   `<folder>/build` after CMake. For flight software of your
   own, start from `python/fsw_starter.py` (no build), `adapter/` (C) or
   `cpp/` (C++) of the export. Its `ADAPTER_GUIDE.md` tells how.
2. Set the run mode beside **Run** in the top bar to
   **SIL (flight software in the loop)**.
3. Click **Run** on the navigation rail, then the tab **Run**.
4. Choose the **Spacecraft**.
   The form finds `fsw_host` by itself and shows its **SHA-256**. It
   also finds a build that you make while the app is open.
5. To use another program, click **Browse...** beside **Program**.
   **Kind** tells which program it is.
6. Tick **I trust this program: it runs on this computer with my user's
   rights.**
   A program that the app built needs no tick. The form says so in
   place of the tick.
7. Click **Run**.
   At the end, you should see **Software › SIL runs** with the
   comparison.

If the run does not start, the form and **Software › SIL runs** tell
why: not built yet, not a program, or not ticked.

The form keeps the program and the options of your last SIL run, for
each scenario and spacecraft. You tick the trust box again each time,
unless the app built the program.

While the run goes, **Software › SIL runs** follows it. It shows the
step and the largest residual so far, with its signal. Its plots show
the residuals and the commands so far.

To end a run at the first large residual, set **Stop above** on the
form. The run then stops at the first residual over that value, and
the reason names the signal and the step.

**Software › SIL runs** lists each SIL run of this session, newest
first. Click a row to see its comparison again.

**After a rebuild,** click **Run** again. The form says "Rebuilt" and
shows the new SHA-256. Tick the box again for the new build, then click
**Run**.

The comparison holds each command that the program sent, against the
value that the modules of the simulation computed:

- the largest residual and the round-trip times;
- the tab **Timing**: p50, p99, maximum and jitter (p99 - p50) of the
  round trip, with a histogram. These are times on this computer;
- a table of every signal with its residuals in the unit of the signal
  (column **Unit**). Known signals have a name in words, such as
  "Commanded torque, body x". Point at a name to see the message name;
  **Ctrl+C** copies both;
- plots over time, in the plot group **Flight software**.

To save the comparison, click **Save report...**. It writes a JSON
report and a CSV file of the residuals.

When a run fails, the comparison shows the step that it stopped at. The
tab **Last inputs** lists the inputs of that step, and the tab **Program
output** names the file that keeps the program's whole output.

To debug your program, tick **Debug mode** before you click **Run**.
There is then no time limit, and the progress strip gives the process ID
to attach a debugger to. To start the program in a debugger, type the
command in **Start through**, such as `xterm -e gdb --args`.

On Linux, the exported `fsw_host` gives the same results as the normal
run, bit for bit, for the templates tested (06, 12 and 13).

## From the command line

```sh
spacemissionstudio export-fsw scenario.json --spacecraft sat-1 --out fsw_out
spacemissionstudio fsw-status scenario.json
spacemissionstudio sil scenario.json --spacecraft sat-1 --binary fsw_out/build/fsw_host \
    --report sil.json --max-error 1e-9
```

With `--max-error`, `sil` exits with status 5 when a residual is larger,
or when the program never wrote a command. You can use this as a check in
CI.

When a run fails, `sil` still writes `--report` and `--residuals-csv`
for the steps run before the failure. The error names a crash by its
signal ("segmentation fault (SIGSEGV, signal 11)"). It also gives the
time and the step, the inputs of that step, and the file with the
program's whole output.

To debug your program in the loop, add `--debug`. Then there is no time
limit, and `sil` prints the process ID and a command to attach a
debugger. Or start the program through a debugger or checker:

```sh
spacemissionstudio sil scenario.json --spacecraft sat-1 --binary build/fsw_adapter_host \
    --wrapper "gdb --args"
```

To fly the programs of several spacecraft in one run, tick them at **Also
fly** on the form, or add `--also sat-2=<program>`. Each spacecraft gets
its own comparison in **Software › SIL runs**.

## Watch the run in ground software

Give a UDP port at **Telemetry to UDP port**, or `--telemetry-port
10015`. The run then sends each message as a CCSDS space packet to that
port of this computer. Load `icd.xtce.xml` of the export in your
telemetry tool (Yamcs, COSMOS) to read them. With **Pace** at
1, you watch the run at its real speed.

`--ground-link tcp:10015` sends more: also the orbit, the wheels, the power
and the events of the run, over TCP without a loss. It has its own file for
the ground tool. In the app it is on **Run › Run**
([See a run in a ground tool](ground-link.md)).

## In a Monte Carlo batch

A batch can fly each case with your program in the loop. In the run mode
**Monte Carlo**, tick **Fly every case with your flight software in the
loop**. The program is the one that you chose in SIL mode. From the
command line:

```sh
spacemissionstudio monte-carlo scenario.json --archive-dir mc \
    --sil sat-1=fsw_out/build/fsw_host
```

The **Monte Carlo** view then has the largest residual, the dropped steps
and your requirement criteria for each case. A case whose program crashed
is a failed case, and `run<N>.flight-software.txt` says why.

## Commands and events

A scenario can send commands to your program at given times: the
`commands` list of its `firmware.sil` entry. Your program declares the
commands it takes, and can report events back. After the run, the tab
**Commands and events** of the comparison lists both. User Manual
chapter 16 shows an example, and `ADAPTER_GUIDE.md` in the export shows
the code.

## Replay a run offline

The app records each SIL run, also a failed one. It keeps the newest 10
runs in `~/.spacemissionstudio/sil-runs`.

1. In **Software › SIL runs**, click the run.
2. Click the tab **Program output**.
3. Click **Replay Offline**. The program runs the recorded steps again,
   without the simulation. The panel tells you if its answers are the
   same as in the run.

To replay under a debugger, click **Copy Replay Command**. Paste the
command in a terminal after `gdb --args`. From the command line, record
a run with `--trace-dir DIR`.

## Limits

- SIL does not run the Mission Sequence. It runs in a Monte Carlo batch
  of a scenario without one.
- One rate group: the dynamics step, or **Flight software every [s]** of
  **Scenario › Environment**.
- The payloads are in the byte order of the host.
- A run at real time (**Pace**) can be late while the window computes. The
  report counts the late steps. From the command line, nothing else
  computes in the process of the run.
- A run can also be on the Software Bus of
  [NASA cFS](cfs.md#command-a-program-of-your-own).
- The link is a Unix-domain socket on Linux, and TCP on 127.0.0.1 on
  Windows.

**More detail:** User Manual chapter 16,
[Exporting the flight software](../../USER_MANUAL.md#exporting-the-flight-software) and
[Running the flight software in the loop](../../USER_MANUAL.md#running-the-flight-software-in-the-loop).

---

**Next:** [Write your flight software in C](flight-software-in-c.md) ·
[Attitude and hardware](attitude-and-hardware.md) ·
[Use the command line](command-line.md)
