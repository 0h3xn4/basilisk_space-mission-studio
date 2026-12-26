# Firmware in the loop: design and slice plan

**Date:** 2026-12-09. **Base:** `develop` at `12cc900` (2.24.0 and "Unreleased").

**Status:** accepted by the owner on 2026-12-11. The owner's decisions of
2026-12-09 are in section 1. On 2026-12-11 the owner answered the
questions of section 17 as this document proposes. Slice FIL-01 put the
decisions FIL-1 to FIL-12 of section 18 into `docs/DECISIONS.md`.

**Timing:** the owner started the work on 2026-12-11, with slices FIL-01
and FIL-02. At that time the last slice of the transparency release R2
("See the pipeline"), TR-R2-22, was in review. Neither slice changes R2.

Paths are relative to `SpaceMissionStudio/` unless they start with
`src/` (the Basilisk framework).

**The feature in short.** A user brings embedded C code for a
spacecraft device. SpaceMissionStudio builds it and flies it against a
simulated device and spacecraft. Then it reports whether the code meets
the user's limits.

**Size scale:** S is 16 h or less, M is 16 h to 60 h, L is more than 60 h.

**Contents**

1. [The owner's request and decisions](#1-the-owners-request-and-decisions)
2. [Summary and recommendation](#2-summary-and-recommendation)
3. [Goals and non-goals](#3-goals-and-non-goals)
4. [What exists today and what FIL reuses](#4-what-exists-today-and-what-fil-reuses)
5. [The users and their workflow](#5-the-users-and-their-workflow)
6. [The process model](#6-the-process-model)
7. [The device interface: the port contract](#7-the-device-interface-the-port-contract)
8. [The reaction-wheel interface, version 1](#8-the-reaction-wheel-interface-version-1)
9. [Test cases and reports](#9-test-cases-and-reports)
10. [The compiler strategy](#10-the-compiler-strategy)
11. [The build pipeline](#11-the-build-pipeline)
12. [Security](#12-security)
13. [Scenario and project file changes](#13-scenario-and-project-file-changes)
14. [How it fits the transparency work](#14-how-it-fits-the-transparency-work)
15. [The later phases](#15-the-later-phases)
16. [Risks](#16-risks)
17. [Open questions](#17-open-questions)
18. [Draft decisions](#18-draft-decisions)
19. [The slice plan](#19-the-slice-plan)

---

## 1. The owner's request and decisions

**The request (2026-12-09):**

> "A user would like to have some kind of
> feature, where they basically could input embedded C code that they
> wrote and which is meant for ADCS devices (like reaction wheels, etc.)
> and test it directly inside of SpaceMissionStudio, with the ultimate goal
> to first validate if their code is working before actually implementing
> it on the real device. This is just one example, but ideally this kind of
> feature would apply to all devices or components, where it makes sense."

**The decisions (2026-12-09), binding:**

| No. | Subject | Decision | Effect on this design |
|---|---|---|---|
| 1 | Scope and order | Phase 1: (a) bring your own C code for the existing attitude flight-software SIL, in the app; (b) a device-level interface for the reaction wheel. Then more devices, one interface at a time. Then embedded-realism options | Sections 5 to 9 cover phase 1 in detail. Section 15 covers the later phases coarsely |
| 2 | Compiler | The user's own compiler when the app finds one. A compiler in the installers as the fallback, with a permissive licence | Section 10: the candidates with measured and sourced numbers, and one recommendation |
| 3 | Timing | Design now. Build after release R2. No code now | Slice FIL-01 has "After:" on the last R2 slice |

---

## 2. Summary and recommendation

1. **Build on the SIL, not next to it.** The app already runs flight
   software as a separate program over a versioned contract
   (`SIL_CONTRACT.md`, version 1). The contract already carries named
   ports with layout hashes. It has a step deadline and a step timeout,
   and it carries the program's own step time. A device interface is a new set of ports on
   the same contract. Phase 1 adds no frame type.
2. **Two new things in the contract, both compatible:** a pipe
   transport (`pipe:`), and port profiles for devices. A program built
   for version 1 still runs.
3. **One process per device instance.** Four wheels with the same
   firmware are four processes, as on the spacecraft four controllers
   are four chips. A crash, a hang or a memory leak stops one process,
   never the app.
4. **The reaction-wheel plant uses Basilisk 2.12.0 as it is.**
   `reactionWheelStateEffector` models the wheel: inertia, friction,
   torque, power and speed limits, jitter. `encoder` models the speed
   measurement. The motor drive (current, voltage, back-EMF, bus
   headroom) is SpaceMissionStudio's own Python `SysModel`. Basilisk has
   no electrical motor model with back-EMF.
5. **Test cases with limits that the user sets,** in the scenario file.
   Eleven standard bench cases and one closed-loop case for the wheel.
   Each verdict has a trace ("How was this computed?").
6. **Compiler: the user's own first, then a bundled `zig cc`.** zig is
   MIT, bundles Clang and LLD and the C library headers, and works
   offline on Linux and Windows. The full zig 0.17.1 tree adds about
   61 MB to each installer (xz, measured). A tree cut to the host target
   adds about 46 MB to the `.deb` and 51 MB to `setup.exe`. That is 10 %
   and 13 % more. TinyCC (LGPL) and MinGW-w64 GCC (GPL) are out by
   the dependency rule.
7. **Phase 1 is about 184 h** in 25 slices (section 19). The later
   phases are about 500 h, estimated coarsely.

---

## 3. Goals and non-goals

### 3.1 Goals

- **G1.** A user chooses a folder with C code, maps it to an interface,
  builds it and runs tests. All of it is in the app, with no CMake and no
  terminal.
- **G2.** The attitude flight software of a spacecraft can be the
  user's own code (decision 1a). This replaces the manual steps of
  `ADAPTER_GUIDE.md` with an app workflow.
- **G3.** A reaction wheel's own firmware runs against a simulated
  wheel: commands, measured speed, bus voltage and time in, motor
  current or voltage out (decision 1b).
- **G4.** Test cases with requirements and limits that the user sets.
  Each verdict is reproducible and traceable.
- **G5.** Exportable evidence: a report, the series, the build record
  and the hashes of each input.
- **G6.** User code never stops or freezes the app. The GUI thread never
  waits on a build or a run (design rule 6).
- **G7.** One interface design for all later devices, versioned.

### 3.2 Non-goals

- **Not a target emulator.** The code runs natively on the host. The
  app does not emulate a Cortex-M or a DSP. The step time on the host is
  not the step time on the device (section 15.3 adds a scale factor).
- **Not hardware in the loop.** No serial port, no CAN adapter and no
  real device in phase 1. The contract allows another transport later
  (`SIL_CONTRACT.md` section 2).
- **Not an IDE.** The app shows the build's findings and opens a file
  in the user's own editor. It does not edit C code.
- **No change to the Basilisk framework.** Every plant model is
  configured or written in SpaceMissionStudio.
- **No C++, Rust or Ada in phase 1.** The interface is C. Code in
  another language can call the C entry points through its own glue
  ("Another language" in `ADAPTER_GUIDE.md`).
- **No interrupts and no RTOS model in phase 1.** The firmware is a step
  function at a fixed rate. Section 15.3 lists the realism options.

---

## 4. What exists today and what FIL reuses

### 4.1 The parts

| Part | Files | What it does | What FIL does with it |
|---|---|---|---|
| **Flight-software export** | `fsw_export/` (`capture.py`, `generate.py`, `model.py`, `documents.py`, `traceability.py`, `digest.py`) | Writes the attitude flight software of one spacecraft as a standalone C project: `generated/fsw_config.c`, `generated/fsw_scheduler.c`, `host/fsw_host.c` (`info`, `replay`, `sil`), `adapter/`, `ICD.md`, `TRACEABILITY.md`, `manifest.json` | Reuses the capture, the payload layouts and `model.layout_hash`. The FIL build writes the adapter part into its own sandbox, not into a user folder |
| **Adapter** | `fsw_export/templates/ADAPTER_GUIDE.md`, `adapter/fsw_adapter.c` | The user edits `fsw_init`, `fsw_reset` and `fsw_step` and builds `fsw_adapter_host` with CMake | Phase 1a automates its five steps in the app |
| **SIL contract** | `fsw_export/templates/SIL_CONTRACT.md`, `sil/contract.py`, `fsw_export/templates/fsw_sil.c` | Version 1: a 28-byte header, frames `HELLO` to `BYE`, port check by name, type, size and layout hash, step deadline and timeout | The device interfaces use it as it is (section 7). FIL adds the `pipe:` address |
| **Transport** | `sil/transport.py`, `fsw_export/templates/fsw_transport.h`, `fsw_transport_socket.c` | Unix-domain socket or TCP on 127.0.0.1, behind a swappable interface | FIL adds `fsw_transport_pipe.c` and `PipeTransport` |
| **SIL session and runner** | `sil/session.py`, `sil/runner.py`, `sil/report.py` | Handshake, lock-step steps, timeouts; the bridge `SysModel` after the last flight-software module; residuals, round trip, dropped steps | FIL reuses `SimulationSide` for every device. The runner gets a device bridge next to the flight-software bridge |
| **Flight Software page** | `gui/fsw_workbench_widget.py`, `gui/sil_dialog.py`, `gui/sil_comparison_widget.py` | Export cards with badges; the SIL options; the comparison | The new **Firmware** tab sits next to it and reuses the badge and comparison widgets |
| **Run mode SIL** | top bar, Run area | One **Run** with a mode (ux-audit U-18) | A closed-loop FIL run is a SIL run. It lists the programs that the app built |
| **User Manual** | `USER_MANUAL.md`, "Exporting the flight software", "Running the flight software in the loop" | The user steps | Slice FIL-24 adds "Testing your own firmware" |

### 4.2 Limits of the SIL today that FIL must handle

- **One rate group,** the dynamics step (User Manual, "The limits"). A
  wheel's speed loop runs at 100 Hz to 1 kHz. The templates' dynamics
  step is often 0.1 s to 10 s. Section 8.6 gives the timing.
- **The program is any binary that the user picks,** with a trust tick
  and its SHA-256 (`SilOptions.expected_sha256`). FIL adds programs that
  the app builds itself (section 12).
- **SIL runs one segment,** no mission sequence and no Monte Carlo.
  FIL bench cases are short and need neither. FIL Monte Carlo is its own
  loop (section 9.6).

### 4.3 What Basilisk 2.12.0 gives for the reaction wheel

| Module | Path | What it models | Use in FIL |
|---|---|---|---|
| `reactionWheelStateEffector` | `src/simulation/dynamics/reactionWheels/` | The wheel's spin state on the hub. Input `rwMotorCmdInMsg` (`ArrayMotorTorqueMsgPayload`). Limits: `u_max` (torque), `u_min` (dead band), `P_max` (power), `Omega_max` (speed: a torque that speeds the wheel up past it is set to 0). Friction (`useRWfriction`): Coulomb `fCoulomb`, static `fStatic`, viscous `cViscous`, Stribeck (`frictionStribeck`, `betaStatic`), and a linear zone below `omegaLimitCycle`. Imbalance: `RWModel` `BalancedWheels`, `JitterSimple`, `JitterFullyCoupled` with `U_s`, `U_d`. Outputs `rwSpeedOutMsg` and one `RWConfigLogMsgPayload` per wheel (speed, applied torque `u_current`, friction) | **The wheel plant.** The motor torque that the FIL motor drive computes goes into `rwMotorCmdInMsg`. The scenario's wheel parameters (`actuators[].params`) stay the source |
| `encoder` | `src/simulation/deviceInterface/encoder/` | Speed quantisation by `clicksPerRotation`, with the signal states `SIGNAL_NOMINAL`, `SIGNAL_OFF`, `SIGNAL_STUCK` (`architecture/utilities/simDefinitions.h`) | **The speed measurement.** The signal states give encoder faults in the realism phase |
| `motorVoltageInterface` | `src/simulation/deviceInterface/motorVoltageInterface/` | Voltage to torque with a gain [N*m/V], a scale factor and a bias. No back-EMF, no current, no bus limit | Not used for the drive. It is too simple for current control. The design keeps it as the "ideal linear" check of the drive model (a test) |
| `ReactionWheelPower` | `src/simulation/power/ReactionWheelPower/` | Electric power from the wheel's mechanical power, two efficiencies and a base power | The power series of the report, next to the drive's own `V*i` |
| `rwMotorTorque`, `rwMotorVoltage` | `src/fswAlgorithms/effectorInterfaces/` | Flight software: body torque to wheel torques, and wheel torque to voltage | The torque command source in the closed-loop case. `rwMotorVoltage` shows how a voltage command looks, but it is flight software, not a plant |

**No Basilisk module models the motor's electrical side with
back-EMF, winding resistance and inductance, or the bus voltage.**
SpaceMissionStudio's power model has no bus voltage either (checked:
no `voltage` in `engine/` or `schema/`). So FIL writes its own motor
drive `SysModel` (section 8.4). This is allowed: the framework is not
changed, and SpaceMissionStudio already has 25 Python `SysModel`
classes in the simulation.

---

## 5. The users and their workflow

### 5.1 The users

| User | What they bring | What they want to know |
|---|---|---|
| **Device firmware engineer** (wheel, torque rod, thruster driver) | The device's control loop in C, often for a Cortex-M with an FPU | Does the loop track commands, keep its limits and survive faults before it goes on the board? |
| **AOCS software engineer** | The attitude flight software in C, or a part of it | Does it fly the spacecraft like the reference? Where do the commands differ? |
| **Systems or test engineer** | Requirements and limits | Evidence: which case passed, with which build of which code |
| **Student or newcomer** | A first controller | A working starter project and clear findings |

### 5.2 The workflow, end to end

The loop is: bring code, map it to an interface, build, run test cases,
read the report, change the code, run again.

1. **Start.** Open **Reports › Firmware**. With no project, the page
   shows its empty state with the primary action **New Firmware
   Test...**.
2. **Choose the interface** (wizard step 1). The list shows what the
   scenario has:
   - **Attitude flight software** of each spacecraft that can be
     exported (the export's rules);
   - **Reaction wheel, version 1** for each wheel of each spacecraft,
     or for all wheels of one spacecraft.
3. **Bring the code** (wizard step 2). Choose a folder. The app lists
   the `.c` and `.h` files it finds, with their count and size. A folder
   without code offers **Create Starter Files**. This writes the
   generated header, a stub that compiles, and a `README.md`, and never
   overwrites a file.
4. **Map the code** (wizard step 3). The app proposes the entry
   functions of the interface (`fil_rw_init`, `fil_rw_reset`,
   `fil_rw_step`). The user can name their own functions instead. The
   generated glue then calls them. Include folders, defines and the C
   standard go here too.
5. **Review** (wizard step 4). A `ValueSheet` shows the interface, the
   rate, the folder and the file count. It also shows the compiler that
   the app found, and the flags. **Create** closes the wizard.
6. **Build** (`Ctrl+B`). A job in the status bar, with progress and
   **Cancel**. The **Build** tab shows the findings (warnings and errors)
   in a `NoteList`, each with file and line. **Open in Editor** opens the
   file in the user's own editor.
7. **Choose the test cases.** The **Tests** tab lists the cases in a
   `DataTable`. **Add Standard Cases** adds the library of the interface.
   Each case has its criteria with limits that the user can edit.
8. **Run the tests** (**Run Tests**, the page's primary action). A job
   in the status bar runs each case in a worker. The table fills as each
   case ends.
9. **Read the report.** The **Report** tab shows the summary, the
   verdicts, the plots and the program's output. **How was this
   computed?** (`Ctrl+Shift+I`) on a verdict opens its trace.
10. **Iterate.** Edit the code in the editor. The project's badge says
    **Source changed**. **Run Tests** builds again first, then runs.
11. **Fly it.** For the closed-loop case, the user chooses **SIL** in the
    run mode. The program list now includes the app's builds, with
    their build time and SHA-256.
12. **Export the evidence.** **Export Evidence...** writes a folder with
    the report and its records (section 9.5).

### 5.3 The GUI, by the design rules

| Element | Where | Design rule |
|---|---|---|
| **Firmware** tab | **Reports**, next to **Exports** and **Flight Software** | Shell: the area keeps its tabs. A device firmware is no part of the Scenario tree, and its tests are a report |
| Project list | Left part of a splitter: a `DataTable` with name, interface, spacecraft and device, last build, last result | Tables: sortable, filterable, copy as TSV. Status as a badge with text and icon, never colour alone |
| Project page | Right part: tabs **Source**, **Build**, **Tests**, **Report** | Surfaces, not lines. No group boxes |
| Status badges | Project list and page header: **Not built**, **Built**, **Build failed**, **Source changed**, **Passed**, **Failed**, **Not run** | Status colours with text (`theme.set_role(..., badge=...)`) |
| Source tab | A `ValueSheet` (folder, files, entry functions, rate, interface version) and the file list as a `DataTable` with SHA-256 | Precision: IDs and hashes copyable, JetBrains Mono |
| Build tab | Compiler and flags as a `ValueSheet`; findings as a `NoteList`; the full compiler output folded, in mono | Notes are a `NoteList`, never dash-led lines |
| Tests tab | Cases in a `DataTable`; the criteria of the selected case in an editable `ValueTable` (metric, comparator, limit, unit) | Every number with its unit in a column |
| Report tab | Summary `ValueSheet`; verdicts `DataTable`; Plotly plots from the template with axis units; limits as dashed lines; the program output | Plots: fixed palette, a legend for more than one series, axis titles with units |
| New Firmware Test wizard | Modal, four steps | Modal dialogs only for multi-step wizards |
| Jobs | Build and tests run in `QThread` workers with progress and **Cancel** | Never freeze: nothing over about 50 ms on the GUI thread |
| Commands | **New Firmware Test...**, **Build Firmware** (`Ctrl+B`), **Run Firmware Tests** (`Ctrl+Shift+T`), **Export Evidence...** in `Ctrl+K` | Keyboard first. FIL-09 checks that no action has these keys today |
| Empty states | Project list: **New Firmware Test...**. Tests: **Add Standard Cases**. Report: **Run Tests** | Each list and table has an empty state with its primary action |

**Why the tests run from their page and not from Run.** The ux-audit
rule U-18 gives one **Run** for the scenario. Each analysis page has its
own **Compute** button. A test suite runs many short bench simulations,
not the scenario. It is an analysis of the firmware, so it runs from its
page. A closed-loop run flies the scenario, so it stays a **Run** in
**SIL** mode.

---

## 6. The process model

### 6.1 The rule

User code always runs in its own process. It never runs in the app's
process, never in a Basilisk process through `ctypes`, and never in a
thread. A segmentation fault, an endless loop, a stack overflow or a
call to `exit()` in user code must not stop the app.

### 6.2 The processes of a test run

| Process | What it runs | Who starts it |
|---|---|---|
| App (GUI) | The page, the job list | The user |
| Test worker | The bench simulation (Basilisk) and the sessions; one at a time per case | The app, as a child process (as the Monte Carlo batch does). A Basilisk crash in a plant model stops the worker, not the app |
| Firmware host | The generated harness and the user's code; one process per device instance | The test worker, with `subprocess.Popen`, no shell |

A closed-loop SIL run keeps today's model: the run's `QThread` runs
Basilisk, and the firmware is a child process.

### 6.3 Crashes, hangs and timeouts

These come from the SIL contract (section 8 of `SIL_CONTRACT.md`) and
`sil/session.py`. FIL keeps them and adds the last three rows.

| Event | Detection | Effect |
|---|---|---|
| The program does not send `HELLO` | Handshake timeout, 30 s | The case fails: "no HELLO" |
| The program crashes | The link closes; `exit_reason()` reads the status and the signal | The case fails with the signal name (`SIGSEGV`) and the last 4000 characters of output |
| The program hangs in a step | Step timeout, default 10 s, no answer at all | The case fails. The app kills the process |
| An answer is late | Step deadline (optional) | A dropped step; the previous command stays, as on a real device |
| The program uses too much memory | A limit, default 1 GiB (section 12) | The allocation fails in the program, or the system stops it. The case fails with the reason |
| The program does not end | 5 s after `BYE` | Killed |
| The worker crashes | The app sees the child's exit | The case is "error" with the reason, not "failed". The suite goes on with the next case |

**An error is not a failure.** A case has three results. **Passed**
and **Failed** compare the criteria with their limits. **Error** means
that the case could not run: a crash, a timeout, a contract error. The report
counts them apart.

### 6.4 The contract: extended, not a new version

The device interfaces need no new frame. Version 1 already carries what
a device needs:

- named ports with a type name, a size and a layout hash;
- a written flag per port, so an input written only at `RESET` can hold
  the device configuration;
- the step [ns] in `HELLO`, which is the device's rate;
- the program's own step time in `OUTPUT`.

FIL adds two things that a version 1 program does not need to know:

1. **The address `pipe:`.** The program reads frames on one inherited
   handle and writes on another. Section 12 says why: no socket, so no
   network is needed at all. The harness moves the two handles away
   from standard input and output before it calls user code. Then the
   user's `printf` goes to the log, not into the frame stream. Programs
   that the user picks keep `unix:` and `tcp:`.
2. **Port profiles.** A device's message types have the form
   `fil.<device>.v<N>.<Kind>`, for example
   `fil.reaction_wheel.v1.Inputs`. The simulation side compares the
   ports with the interface definition instead of with a spacecraft's
   flight software.

**Version 2 is reserved** for what version 1 cannot carry: several rates
in one program, variable-length frames for bus encoding (section 15.4),
and fault frames. The simulation will then speak 1 and 2 and answer in
the version of the `HELLO`. Old exports keep running.

---

## 7. The device interface: the port contract

### 7.1 One definition, three outputs

Each interface is data in Python: `spacemissionstudio/fil/interfaces/`,
one module per device. A definition holds the interface's name and
version, its default rate and allowed rates, and its signals. Each
signal has a name, a C type, a unit, a range, a direction (input,
output, telemetry, configuration) and a description.

From that one definition the app makes:

| Output | File | For whom |
|---|---|---|
| The C header | `fil_<device>_v<N>.h` | The user's code: the structs, the entry points, the constants |
| The C stub and glue | `fil_<device>_stub.c`, `fil_<device>_ports.c` | The stub compiles and does nothing safe. The glue fills the port tables of `fsw_ports.h` |
| The interface ICD | `FIL_<DEVICE>_V<N>.md` and a section of `compliance/docs/ICD.md` | The reader: each signal with unit, type, range and rate |

A test (`tests/test_fil_interfaces.py`) checks three things. The header
compiles with `-std=c99 -Wall -Wextra -Werror -pedantic`. The layout
hash of each struct agrees with `fsw_export.model.layout_hash`. The ICD
lists each signal.

### 7.2 The C form

```c
/* fil_reaction_wheel_v1.h (generated; do not edit) */
#include <stdint.h>

#define FIL_RW_INTERFACE_VERSION 1u

typedef struct { /* written once, at reset */ ... } FilRwConfig;
typedef struct { /* each step, simulation to firmware */ ... } FilRwInputs;
typedef struct { /* each step, firmware to simulation */ ... } FilRwOutputs;
typedef struct { /* each step, optional, compared or plotted */ ... } FilRwTelemetry;

void fil_rw_init(void);
void fil_rw_reset(const FilRwConfig *config, const FilRwInputs *inputs);
void fil_rw_step(const FilRwInputs *inputs, FilRwOutputs *outputs, FilRwTelemetry *telemetry);
```

- **Fixed-width types only:** `float`, `double`, `int32_t`, `uint32_t`,
  `uint8_t`, `uint64_t`. No `int`, no `long`, no `bool`, no enum in a
  struct: their size differs between targets.
- **Natural alignment, no packing pragma.** The fields are in an order
  that leaves no padding on 32-bit and 64-bit targets. A test checks
  `sizeof` on `-m32` and `-m64` where the compiler can do both.
- **The firmware owns no pointer** to the simulation's memory. The
  harness copies the payloads in and out.
- **Entry points are plain functions,** no callbacks. Thus a firmware
  that runs from a timer interrupt on the device needs a call to
  `fil_rw_step` there and nothing more.

### 7.3 Versions

- An interface has a version, `v1`, `v2`, and so on. The version is in
  the header's name, in the macro, in the message types and in the
  scenario file.
- **A change that alters a struct's layout** (a field added, removed,
  retyped or moved) **makes a new version.** The old version stays in
  the app and builds as before. A project moves to a new version only
  when the user says so. **Upgrade Interface...** shows each change.
- A change of a unit or of a meaning is also a new version, even when the
  layout stays.
- A change to a comment, a range or the plant model is not a new
  version.

### 7.4 Units

- SI units in the physical signals, as Basilisk uses them: `[N*m]`,
  `[rad/s]`, `[A]`, `[V]`, `[s]`. Temperature in `[degC]`, as a device
  data sheet gives it.
- **The unit is in the signal's name** as a suffix:
  `cmd_torque_Nm`, `speed_meas_rad_s`, `bus_voltage_V`. Thus the user's
  code shows the unit at each use.
- **Raw counts where a device gives counts:** an encoder gives
  `encoder_count` (`uint32_t`, it wraps). Version 1 gives engineering
  values and the one count that wheel firmware commonly reads. Raw ADC
  counts and fixed-point forms come with the realism options
  (section 15.3).
- Physical signals are `float` (32 bits): that is the type of a
  Cortex-M4F or M7 FPU. Time is `uint64_t` [ns], as in Basilisk.

### 7.5 Fixed step and timing

- The firmware is a step function at a fixed rate: `fil_rw_step` runs
  once each device period, `T_dev = 1 / f_dev`.
- **The order inside a device step:** the simulation writes the inputs,
  which are the state at the start of the step. The firmware computes
  its outputs. The plant applies them over the step. This is a latency of
  one device step from measurement to actuation, as on hardware with a
  sample-and-hold. It is the default and the report says it.
- The rate is a property of the project (default 100 Hz for the wheel;
  allowed 10 Hz to 10 kHz). Section 8.6 gives how the rate meets the
  dynamics step.

---

## 8. The reaction-wheel interface, version 1

### 8.1 The boundary

```
  attitude flight software          FIL device task (rate f_dev)                Basilisk dynamics
  (reference modules or SIL)
  rwMotorTorque ──torque cmd──▶ [ wheel firmware process ] ──i or V──▶ motor drive (SMS) ──torque──▶ reactionWheelStateEffector
                                       ▲                                     │                              │
                                       │                                     ▼                              ▼
                                       └──── speed, count, current, bus ◀── current sensor ◀──── encoder ◀── wheel speed
```

The firmware sits where the wheel's own controller sits: between the
spacecraft's torque command and the motor's power stage.

### 8.2 The signals

**Configuration** (`FilRwConfig`, written at `RESET`; the plant's
nominal values from the scenario, as a data sheet gives them). The
firmware can use them or its own constants. The report shows a
**Configuration differs** note when a telemetry echo disagrees.

| Signal | C type | Unit | Range | Source |
|---|---|---|---|---|
| `rate_ns` | `uint64_t` | [ns] | 100 000 to 100 000 000 | Project rate |
| `kt_Nm_per_A` | `float` | [N*m/A] | more than 0 | Plant parameter |
| `ke_V_s_per_rad` | `float` | [V*s/rad] | more than 0 | Plant parameter |
| `winding_resistance_ohm` | `float` | [ohm] | more than 0 | Plant parameter |
| `winding_inductance_H` | `float` | [H] | 0 or more | Plant parameter |
| `current_max_A` | `float` | [A] | more than 0 | Plant parameter |
| `wheel_inertia_kg_m2` | `float` | [kg*m^2] | more than 0 | The wheel's `Js` |
| `speed_max_rad_s` | `float` | [rad/s] | more than 0 | The wheel's `Omega_max`, converted from [RPM] |
| `torque_max_Nm` | `float` | [N*m] | more than 0 | The wheel's `u_max` |
| `encoder_counts_per_rev` | `uint32_t` | [counts] | 1 to 2^20 | Plant parameter |
| `wheel_index` | `uint32_t` | [-] | 0 to 15 | The wheel's place in the spacecraft's list |

**Inputs** (`FilRwInputs`, each step):

| Signal | C type | Unit | Source in the simulation |
|---|---|---|---|
| `time_ns` | `uint64_t` | [ns] | Simulation time since reset |
| `cmd_mode` | `uint32_t` | [-] | 0 idle, 1 torque, 2 speed. From the test profile; torque in the closed loop |
| `cmd_seq` | `uint32_t` | [-] | Counts up by one at each new command. A frozen value means "no new command" |
| `cmd_torque_Nm` | `float` | [N*m] | The wheel's element of `ArrayMotorTorqueMsgPayload` from `rwMotorTorque`, or the profile |
| `cmd_speed_rad_s` | `float` | [rad/s] | The profile (speed mode) |
| `speed_meas_rad_s` | `float` | [rad/s] | The `encoder` output for this wheel |
| `encoder_count` | `uint32_t` | [counts] | The wheel angle in counts, modulo 2^32 |
| `current_meas_A` | `float` | [A] | The motor current at the end of the last step, with the current sensor's noise and step size |
| `bus_voltage_V` | `float` | [V] | The bus voltage: a parameter or the profile |
| `temperature_degC` | `float` | [degC] | A parameter in phase 1; from the thermal model later |

**Outputs** (`FilRwOutputs`, each step; each must be written, or the
step counts as "not written"):

| Signal | C type | Unit | Effect in the plant |
|---|---|---|---|
| `drive_mode` | `uint32_t` | [-] | 0 off (the bridge is open, the wheel coasts), 1 current control, 2 voltage control |
| `current_cmd_A` | `float` | [A] | The current set point (mode 1) |
| `voltage_cmd_V` | `float` | [V] | The winding voltage (mode 2) |
| `status_flags` | `uint32_t` | [-] | Bits: 0 overspeed, 1 overcurrent, 2 undervoltage, 3 over-temperature, 4 command timeout, 5 internal fault, 8 to 31 the user's own. The test criteria read them |

**Telemetry** (`FilRwTelemetry`, optional): `speed_est_rad_s` [rad/s],
`torque_est_Nm` [N*m], `config_echo_kt_Nm_per_A` [N*m/A], and
`debug[8]` (`float`, the user's own; plotted, not judged).

### 8.3 The rates

| Signal group | Rate |
|---|---|
| Inputs, outputs, telemetry | Each device step, `f_dev` (default 100 Hz) |
| Configuration | Once, at `RESET` |
| Torque command in the closed loop | The flight software's step; the device sees the last command (zero-order hold). `cmd_seq` counts up at each flight-software step |

### 8.4 The plant model and its parameters

The plant has four parts. In each step of the device task, the
firmware's outputs arrive first. Then the motor drive computes the
current and the torque. Then Basilisk integrates the wheel, and the
sensors measure.

**1. The motor drive** (SpaceMissionStudio's own `SysModel`,
`fil/plants/wheel_drive.py`). A brushless DC motor with an ideal
commutation, modelled as one winding:

- **Off (mode 0):** `i = 0`. The wheel coasts on friction.
- **Voltage control (mode 2):** the bridge gives
  `V = clamp(voltage_cmd_V, -d_max*V_bus, +d_max*V_bus)`. The current
  follows `L di/dt = V - R*i - k_e*omega`. The drive solves this exactly
  over the step for constant `V` and `omega`:
  `i(t+T) = i_inf + (i(t) - i_inf)*exp(-T*R/L)` with
  `i_inf = (V - k_e*omega)/R`. With `L = 0` it is `i = i_inf`. The
  current is then clamped to `+-current_max_A` (the driver's hardware
  limit).
- **Current control (mode 1):** an inner current loop that the drive
  hardware closes. The set point is clamped to `+-current_max_A`. The
  loop follows it with a first-order lag `tau_i` (default 0: ideal). The
  current is then limited by the voltage that the bus can give:
  `|R*i + k_e*omega| <= d_max*V_bus`. Near top speed or at a low bus
  voltage, the current falls, as on a real wheel.
- **Torque:** `u = k_t*i`. It goes into the wheel's element of the
  `ArrayMotorTorqueMsgPayload` that `reactionWheelStateEffector` reads.
  The other wheels' elements pass through unchanged.
- **Electric power:** `P = V*i`, and the bus current `P / V_bus`.

**2. The wheel** (`reactionWheelStateEffector`, Basilisk, configured
from the scenario's wheel as the normal run configures it). It applies
the wheel's own limits after the drive: `u_max`, `u_min`, `P_max`,
`Omega_max`, the friction and the imbalance. A FIL run keeps these
values. Thus the firmware meets the same wheel as the normal run.

**3. The speed sensor** (`encoder`, Basilisk): the speed, quantised by
`clicksPerRotation`. FIL adds the angle in counts (`encoder_count`),
which it integrates from the wheel speed at the device step.

**4. The current sensor** (in the motor drive): the current plus a
Gaussian noise `sigma_i` and a step size `lsb_i`. The noise has its
own seed from `sim_settings.seed` and the module tag
(`engine/seeds.py`), so a case gives the same numbers each time.

**The parameters** are in the plant section of the project
(section 13). The defaults suit a small wheel like the templates' custom
wheel. The app marks each value as "default" until the user sets it.

| Parameter | Symbol | Unit | Default | Note |
|---|---|---|---|---|
| Torque constant | `k_t` | [N*m/A] | 0.02 | |
| Back-EMF constant | `k_e` | [V*s/rad] | 0.02 | Equal to `k_t` in SI for an ideal motor; the app warns when they differ by more than 5 % |
| Winding resistance | `R` | [ohm] | 2.0 | |
| Winding inductance | `L` | [H] | 0.0005 | 0 gives the static model |
| Driver current limit | `current_max_A` | [A] | 2.5 | `k_t*current_max_A` should exceed `u_max`; else the app notes it |
| Maximum duty | `d_max` | [-] | 0.95 | |
| Current loop lag | `tau_i` | [s] | 0 | |
| Bus voltage | `V_bus` | [V] | 28.0 | A constant, or the case's profile |
| Current sensor noise | `sigma_i` | [A] | 0.005 | |
| Current sensor step | `lsb_i` | [A] | 0.001 | |
| Encoder resolution | `encoder_counts_per_rev` | [counts] | 1024 | Basilisk's `clicksPerRotation` |
| Temperature | `temperature_degC` | [degC] | 20.0 | A constant in phase 1 |

The wheel's own parameters (`Js`, `Omega_max`, `u_max`, `u_min`,
`P_max`, friction, `RWModel`) stay in `actuators[].params`, where the
normal run reads them. FIL does not copy them.

### 8.5 The two kinds of run

| Kind | What it is | When |
|---|---|---|
| **Bench** | One wheel on a hub that cannot turn: a spacecraft with a hub inertia of 1e9 kg*m^2 and no orbit environment. The commands come from the case's profile | The standard cases RW-01 to RW-11. Fast: seconds per case |
| **Closed loop** | The scenario's spacecraft with its attitude flight software (the Basilisk modules, or the user's own through the SIL). Some or all wheels run the firmware | Case RW-12, and any SIL run |

### 8.6 The rate and the dynamics step

Basilisk integrates the wheel's speed at the dynamics task's rate. A
device task that runs faster than the dynamics task would read a speed
that does not change between dynamics steps. So:

- **Bench:** the dynamics step is the device period. The bench has
  nothing else to compute.
- **Closed loop:** the run copy of the scenario (not the scenario
  itself) gets the device period as its dynamics step. The flight
  software keeps its own period, which must be an integer multiple of
  the device period; the app refuses another ratio with the reason.
  Before the run, the page shows the number of steps and an estimate of
  the run time, measured from the first 100 steps.
- The app records the changed step in the run's provenance, under
  `firmware`.

The device task is a Basilisk task of its own, `fil_<spacecraft>`, at
the device period. It holds the bridge (one session per wheel), the
motor drive and the sensors, with priorities that give the order of
section 8.4.

### 8.7 The standard test cases

The limits are defaults. The user changes each limit on the **Tests**
tab. "From the scenario" means that the default comes from the wheel's
parameters, and the app shows which one.

| ID | Case | Profile | Criteria (default limits) |
|---|---|---|---|
| RW-01 | Power on and idle | Reset at 0 rad/s, idle for 2 s | Outputs written at each step; `abs(i) <= 0.01 A`; `status_flags == 0` |
| RW-02 | Torque step | Torque mode, 0 to 50 % of `u_max` at 1 s, hold 2 s | Rise time 10 % to 90 % of the motor torque `<= 0.05 s`; overshoot `<= 10 %`; steady-state error `<= 2 %` of the command |
| RW-03 | Sign convention | Torque mode, +10 % then -10 % of `u_max`, 1 s each | The wheel speed changes with the sign of the command along `gsHat_B` (a sign error fails here) |
| RW-04 | Torque reversal through zero speed | Torque mode, a ramp from +20 % to -20 % of `u_max` over 10 s, from 50 rad/s | The speed crosses zero; no stop longer than 0.5 s near zero (stiction); `abs(i) <= current_max_A` |
| RW-05 | Speed step | Speed mode, 0 to 100 rad/s at 1 s | Rise time `<= 5 s`; overshoot `<= 5 %`; settled within 1 % in `<= 10 s` |
| RW-06 | Speed hold under friction | Speed mode, 300 rad/s for 60 s | RMS speed error `<= 0.5 rad/s` after settling |
| RW-07 | Speed limit | Speed mode, a command 10 % over `Omega_max` (from the scenario) | `abs(omega) <= Omega_max`; overspeed flag within 0.1 s of crossing the firmware's own limit |
| RW-08 | Current limit at high speed | Torque mode, 100 % of `u_max` from 80 % of `Omega_max` | `abs(i) <= current_max_A`; fewer than 5 sign changes of the voltage per second (no chatter) |
| RW-09 | Bus voltage drop | Speed mode at 70 % of `Omega_max`; the bus falls from 28 V to 20 V at 2 s for 3 s | Undervoltage flag within 0.1 s; the speed error stays bounded (`<= 10 %`); recovery within 2 s after the bus returns |
| RW-10 | Command timeout | Torque mode; `cmd_seq` stops counting at 2 s | Within 0.5 s the firmware goes to its safe state: `abs(u) <= 1 %` of `u_max`, timeout flag set |
| RW-11 | Step time budget | RW-05 again | The program's own step time (`OUTPUT`'s field), 99th percentile, `<= 50 us` on the host; dropped steps `== 0` with the deadline at the device period |
| RW-12 | Closed loop | The scenario's attitude manoeuvre with the firmware on each wheel | The pointing error at the end of the run `<= 1.1` times the reference run's; the wheel speeds within `Omega_max` |

The user can add cases of their own. A case has a profile for each input
of section 8.2, made of segments: hold, step, ramp, sine. Its criteria
come from the metric library (section 9.2).

---

## 9. Test cases and reports

### 9.1 The model

```
FirmwareProject
  ├── interface (kind, version), spacecraft, device instance(s)
  ├── source (folder, files, entry functions, flags)
  ├── plant (section 8.4)
  └── cases[]
        ├── id, title, requirement (the user's own ID and text)
        ├── kind (bench | closed_loop), duration [s]
        ├── profile: segments per input signal
        ├── dispersions (optional, section 9.6)
        └── criteria[]: metric, signal, comparator, limit, unit, window
```

### 9.2 The metric library

Each metric is a function of the recorded series. It gives a value and
a `Trace` (`engine/trace.py`) with its equation, its inputs and the
sample where it happened. The equations go into the catalogue
`engine/equations.py` with the ids `fil.<metric>`.

| Metric | Unit | Definition |
|---|---|---|
| `rise_time` | [s] | Time from 10 % to 90 % of the step, measured from the step's start |
| `overshoot` | [%] | Largest excursion past the final value, divided by the step size |
| `settling_time` | [s] | Last time the signal leaves the band of the given width around the final value |
| `steady_state_error` | the signal's unit | Mean error over the last 10 % of the window |
| `max_abs`, `min`, `max` | the signal's unit | Over the window |
| `rms_error` | the signal's unit | Root mean square of command minus signal over the window |
| `flag_latency` | [s] | From an event (a threshold crossed, a profile change) to the first step with the bit set |
| `sign_changes_rate` | [1/s] | Sign changes per second |
| `step_time_p99` | [us] | 99th percentile of the program's own step time |
| `dropped_steps`, `unwritten_steps` | [-] | Counts |
| `max_residual` | the signal's unit | Largest difference from a reference run (the flight-software case) |
| `ratio_to_reference` | [-] | Metric of this run divided by the same metric of the reference run |

### 9.3 Verdicts

- A criterion passes when its metric meets the comparator and the limit.
- A case passes when each criterion passes. A case with an **Error**
  (section 6.3) has no verdict.
- The report shows the margin of each criterion (`limit - value`, with
  the sign that makes a positive margin good).
- **Not judged:** telemetry `debug[]` and the plots. They help the user
  find the cause.

### 9.4 The report

| Part | Content | Widget |
|---|---|---|
| Summary | Project, interface and version, spacecraft and device, build key and SHA-256 of the program, compiler, date (ISO 8601 UTC), cases passed, failed and with errors | `ValueSheet` |
| Verdicts | One row per criterion: case, requirement, metric, value, limit, margin, unit, verdict | `DataTable` |
| Plots per case | Command and response; current and its limit; voltage and the bus; speed and `Omega_max`; status bits as steps; the program's step time | Plotly, from the template |
| Findings | Build warnings, limits that the plant applied (current, bus headroom, `u_max`, `Omega_max`), configuration differences | `NoteList` |
| Program output | The last 4000 characters per case | Mono text, folded |

### 9.5 Exportable evidence

**Export Evidence...** and `spacemissionstudio fil test --out <folder>`
write:

| File | Content |
|---|---|
| `fil_report.json` | The full report, with the schema version `fil_report` 1 |
| `fil_report.html` | The same report, offline: no script and no font from the network |
| `cases/<id>.csv` | The series of each case at the device step |
| `build.json` | The build record (section 11.4): compiler, flags, findings, the SHA-256 of each source file and of the program |
| `interface/` | The generated header and the interface ICD as built |
| `provenance.json` | The run provenance of each case, with the `firmware` block (section 14) |
| `scenario_as_run.json` | The scenario as run, as `run` writes it |

`compliance/docs/ICD.md` describes `fil_report.json` (slice FIL-18).

### 9.6 Monte Carlo with user code

A bench case can have dispersions of the plant: `k_t`, `k_e`, `R`, `L`,
the friction values, the bus voltage, the sensor noise, the initial
speed. The spread models are those of the Monte Carlo page
(`engine/monte_carlo.py`).

- **A new process per case run** (the default): each run starts from a
  fresh program. This shows the code's behaviour from power-on.
- **Reset between runs** (an option, faster): one process, a second
  `RESET` per run (the contract allows it). The app runs the first case
  run again at the end and compares it bit for bit with the first
  result. A difference is a finding: "the firmware keeps state across
  a reset".
- The statistics per criterion: the pass rate, the worst run and the
  percentiles of the metric. **Run This Case** replays one run.

### 9.7 Reproducibility

- The same program (SHA-256), the same scenario as run and the same
  seeds give the same series. The suite checks this: it runs RW-01 twice
  and compares bit for bit. A difference is a finding ("the firmware
  is not deterministic": uninitialised memory or a clock read).
- The build adds `-ffp-contract=off` (GCC, Clang, zig) or `/fp:precise`
  (MSVC). A fused multiply-add on one computer and not on another would
  change the last bits.
- The report names what it cannot hold constant: the host's CPU and the
  compiler's version. The step time depends on them.

---

## 10. The compiler strategy

### 10.1 The order

1. **The compiler that the user chose** in **Settings** (a path), if
   any.
2. **A compiler that the app finds:**
   - Linux: `$CC` if set, then `cc`, `gcc`, `clang` on the `PATH`.
   - Windows: MSVC `cl.exe` through `vswhere.exe` (the Visual Studio
     installer's tool) and the environment of `vcvars64.bat`, then
     `clang-cl`, `clang` and `gcc` on the `PATH`.
   - The app runs `--version` and `-dumpmachine` (or `cl` with no
     argument) once, in a worker, and keeps the result per path and
     modification time.
   - The app tries a small C file, a "probe", with the chosen flags.
     A compiler that fails the probe is listed with the reason (for
     example: no `stdint.h`, so the C library headers are not
     installed).
3. **The bundled compiler,** when the installers have it and nothing
   else passes the probe. The **Build** tab always names the compiler
   that built the program.

### 10.2 The candidates

The rule: "Anything new is permissively licensed, pinned, in the `gui`
extra only, and recorded." The sizes below compare with the 2.24.0
installers. `spacemissionstudio_2.24.0_amd64.deb` has 441 676 760 bytes.
`spacemissionstudio-2.24.0-setup.exe` has 387 667 540 bytes. Both sizes
come from the release, read with the GitHub API on 2026-12-09.

| Candidate | Licence | Fits the rule? | Linux | Windows | C standards | Size added | How the app calls it |
|---|---|---|---|---|---|---|---|
| **`zig cc`, zig 0.17.1** | MIT (zig). The tree holds parts under other licences: LLVM's libc++ and libunwind (Apache-2.0 with LLVM exception), musl (MIT), the mingw-w64 headers (public domain and ZPL, for example `windows.h`: "placed in the Public Domain"), glibc's ABI lists and headers (LGPL-2.1, with its `LICENSES` file), the Linux kernel's user headers (GPL-2.0 with the syscall note) | Yes, if the tree is cut to permissive parts (section 10.3) | Yes, with its own C library headers; no system package needed | Yes, with mingw-w64 headers; no Visual Studio needed | C89 to C23, by the Clang it bundles (zig's documentation; not checked here) | Measured, see 10.3 | `zig cc <clang flags>`: the same flags as Clang |
| **LLVM/Clang** (the LLVM project's release) | Apache-2.0 with LLVM exception | Yes | A compiler, but **no C library**: it needs the system's `libc6-dev` headers, which a user without build tools does not have | A compiler, but **no C library**: it needs the Windows SDK and the MSVC runtime headers, which may not be redistributed | C89 to C23 | Not measured: the download from GitHub was refused by this session's network rules | `clang <flags>` |
| **llvm-mingw** (Clang, LLD and the mingw-w64 runtime) | Apache-2.0 with LLVM exception, mingw-w64 (public domain and ZPL) | Yes, after a check of each part | No (a Windows tool chain) | Yes, complete | C89 to C23 | Not measured (same reason) | `clang <flags>` |
| **TinyCC** | LGPL-2.1 | **No** (not permissive). The Qt exception covers the GUI toolkit only | Yes | Yes | C99, with gaps; few warnings | Not measured | `tcc <flags>` |
| **MinGW-w64 GCC** | GCC: GPL-3.0 with the runtime exception | **No** (not permissive) | No | Yes | C89 to C23 | Not measured | `gcc <flags>` |

### 10.3 The measured numbers for zig

Measured on 2026-12-09 in this session's Linux container, from the
`ziglang` wheels on PyPI (the zig project's builds, repackaged; the
wheel's `LICENSE` is the zig MIT licence):

| Item | Linux x86_64 | Windows x86_64 |
|---|---|---|
| Wheel `ziglang-0.17.1` (download) | 101 083 562 bytes | 101 924 940 bytes |
| Unpacked tree | 413 MB | 417 MB |
| The `zig` executable alone | 177 MB | (not split out) |
| The C library headers of all targets (`lib/libc/include`) | 142 MB | (the same) |
| Full tree, `tar` and `xz -6` (an estimate of the installer's growth) | 60 856 648 bytes | 61 699 532 bytes |
| Tree cut to the host target, unpacked | 248 MB | 312 MB |
| Tree cut to the host target, `tar` and `xz -6` | 46 254 092 bytes | 51 375 672 bytes |
| Growth of the 2.24.0 installer, cut tree | +10.5 % (`.deb`) | +13.3 % (`setup.exe`) |

**The cut tree** leaves out: `libcxx`, `libcxxabi`, `libtsan`,
`libunwind`, `lldb`, `docs`, the C libraries of the other systems
(`mingw`, `wasi`, `darwin` on Linux; `glibc`, `musl`, `wasi`, `darwin`
on Windows) and the headers of the other targets. On Linux it keeps
`x86_64-linux-*`, `x86-linux-*`, `any-linux-any`, `generic-glibc` and
`generic-musl`. On Windows it keeps `any-windows-any`.

**A licence-clean Linux tree** also leaves out `glibc` and
`generic-glibc`, and builds for `x86_64-linux-musl`, statically. The
program then needs no system C library, and no LGPL file ships. The
Linux kernel's user headers (`any-linux-any`) stay: the syscall note
allows their use by programs. Slice FIL-03 measures this tree and checks
it with the owner.

The `.deb` uses `xz` and the Windows installer `lzma2/max`
(`packaging/windows/spacemissionstudio.iss`, `Compression=lzma2/max`).
So the `xz -6` sizes are a fair estimate, not a measurement of a built
installer. Slice FIL-22 measures the real installers.

### 10.4 What this session could not measure

- **The compile time of zig.** This session's permission system refused
  to run a downloaded program. Thus the time of a first compile (zig
  builds its C runtime once and keeps it in its cache) and of later
  compiles is open. Slice FIL-03 measures both on Linux and Windows CI.
- **That the cut tree still compiles.** The same reason. FIL-03 checks
  it.
- **The sizes of LLVM, llvm-mingw and TinyCC:** the network rules of
  this session refused the downloads from GitHub and Savannah.
- **MSVC detection** (`vswhere.exe` and `vcvars64.bat`): no Windows
  here. FIL-02 measures it on the Windows CI runner.
- **C23 support in the zig 0.17.1 Clang:** taken from zig's
  documentation, not checked.

### 10.5 The recommendation

**`zig cc` is the bundled fallback.** It is pinned (0.17.1, or the
newest release when FIL-03 starts) and cut to the host target. It is in
the `.deb` and in `setup.exe` only. The reasons:

1. It is the only candidate that compiles hosted C on both platforms
   with no other download. It brings its own C library headers.
2. MIT licence; the parts with other licences can be left out
   (section 10.3).
3. One command line on both platforms, with Clang's flags and Clang's
   warnings.
4. It can also build for other targets (32-bit x86, Arm). The realism
   options need that (section 15.3).
5. The PyPI wheel gives a pinned, hashed source. The release workflow
   takes it from `packaging/constraints-hashes.txt` and so needs no new
   download host.

**A pip installation does not get it.** 101 MB is too much for the
`gui` extra, and a pip user has a compiler more often. This is a
departure from the rule's "in the `gui` extra" (open question Q1).

**If zig fails in FIL-03,** the fallback is llvm-mingw on Windows and
the user's own compiler on Linux. Examples of a failure: too slow at
first use, a cut tree that does not work, a licence part that cannot be
left out. Where no compiler is found, a clear message says so.

**Risk:** zig is before its version 1.0. Its `cc` command has been
stable since 0.9, but the pin and the probe protect the app. A new zig
comes only with a test run of the full FIL suite.

---

### 10.6 The measurements on Linux (slice FIL-03)

`scripts/fil_compiler_spike.py` measured zig 0.17.1 from its PyPI wheel
(SHA-256 `ea6cc5d8...4b54`) on 2026-12-25. The host was the cloud
container, a Linux x86-64 computer with 4 cores, under load from a test
run. The cut tree keeps musl, its headers and the kernel's user headers
(owner answer Q3). It leaves out glibc, MinGW-w64, the BSDs, Darwin and
WASI.

| Tree | Files | `tar.xz -6` | Probe, first | Probe, again | 2000 lines, first | 2000 lines, again |
|---|---|---|---|---|---|---|
| Full | 373.4 MB | 59.6 MB | 22.5 s | 0.02 s | 0.47 s | 0.02 s |
| Cut | 250.8 MB | 47.0 MB | 29.6 s | 0.03 s | 0.51 s | 0.03 s |

The first compile builds zig's C runtime into its cache, about 25 s.
After that a 2000-line file compiles in about 0.5 s. The same file again
is a cache hit. The app's own probe and the reference firmware build with
the cut tree, and RW-01, RW-03, RW-05 and RW-11 pass with it. The cut
tree, 47 MB, fits the estimate of section 10.3 and owner answer Q2. The
Windows numbers need the Windows CI runner: the slice's script runs
there unchanged.

## 11. The build pipeline

### 11.1 The steps

All steps run in a worker (`QThread` for the app, the same code for the
command line), with progress and **Cancel**.

1. **Snapshot.** The app copies the project's source files from the
   user's folder into a new sandbox folder and hashes each (SHA-256).
   The build reads only the snapshot. Thus a file that changes during
   the build cannot give a program that matches no record. Limits:
   2000 files, 50 MB; hidden folders and `build*` folders are left out.
2. **Generate.** The app writes the interface header, the glue and the
   harness (`fsw_sil.c`, `fsw_transport_pipe.c`, the host `main`). For
   the attitude flight software, it also writes the adapter part of the
   export (`fsw_export.generate`, the adapter only).
3. **Compile.** One compiler call per `.c` file, with a time limit of
   60 s per file. The calls run in parallel, one per CPU core, at most
   8.
4. **Link** into `fil_<device>_host` (`.exe` on Windows).
5. **Record** the build (section 11.4).
6. **Probe.** The app starts the program with `info` and reads its
   ports. A program that does not list the expected ports fails the
   build.

### 11.2 The folders

| Folder | Content | Kept |
|---|---|---|
| `<app data>/fil/projects/<project id>/builds/<build key>/src/` | The snapshot | The last 5 builds of each project |
| `.../gen/` | The generated files | Same |
| `.../obj/`, `.../bin/` | Objects and the program | Same |
| `<app data>/fil/cache/zig/` | zig's cache (`ZIG_GLOBAL_CACHE_DIR`, `ZIG_LOCAL_CACHE_DIR`) | Until **Clear Build Cache** |
| `<app data>/fil/runs/<run id>/` | The working folder of each program run | Until the report is closed or exported |

`<app data>` is the app's data folder of `temp_folders.py`. On Linux
the folders have mode 0700.

### 11.3 The flags

| Profile | GCC, Clang, zig | MSVC |
|---|---|---|
| Base (always) | `-std=<c99\|c11\|c17>` (default `c11`), `-O2`, `-g`, `-ffp-contract=off`, `-fno-common` | `/std:c11` or `/std:c17`, `/O2`, `/Z7`, `/fp:precise` |
| Warnings, "embedded" (default) | `-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wdouble-promotion -Wfloat-equal -Wcast-align -Wstrict-prototypes -Wmissing-prototypes -Wundef -Wvla` | `/W4` |
| Warnings, "minimal" | `-Wall` | `/W3` |
| Warnings as errors (option, off) | `-Werror` | `/WX` |
| The user's own | Defines (`-D`), include folders (`-I`, inside the source folder only) and extra flags | The same |

**Refused flags.** Some flags load code into the compiler or read files
outside the snapshot. The app refuses them and says why:

- `-fplugin`, `-load`, `-Xclang`, `-specs`;
- `@<file>` response files, `-B`, `--sysroot`;
- `-isystem` or `-I` outside the source folder;
- `/analyze:plugin` on MSVC.

**Warnings are findings.** The app reads the diagnostics of GCC and
Clang (`file:line:column: warning: text [-Wflag]`) and of MSVC
(`file(line): warning C4xxx: text`). Each becomes a row in the
**Build** tab's `NoteList` and in the **Problems** panel, with the
file, the line and the flag. A finding in a generated file is a bug of
the app, and the note says so.

### 11.4 The build record and the cache

`build.json`, next to the program:

- the build key;
- the compiler: path, version text, target, and its SHA-256 for the
  bundled one (a known value);
- each command line, as run;
- the findings;
- the SHA-256 of each snapshot file, each generated file and the
  program;
- the interface and its version;
- the time (ISO 8601 UTC) and the app's version.

**The build key** is a SHA-256 over the snapshot's file hashes, the
generated files, the flags and the interface version. It also covers the
compiler's identity: path, version text and modification time. A build with a key
that exists reuses its program. Thus **Run Tests** after a change of a
limit does not build again.

---

## 12. Security

The user's code is native code. It runs with the user's rights. The app
cannot make it safe. It can make it isolated, visible and deliberate.

### 12.1 The rules

1. **Never in the app's process.** (Section 6.)
2. **The app runs only what it built or what the user chose.** A
   program runs when one of these is true:
   - the app built it, and its SHA-256 equals the one in the build
     record (checked again right before the start, as
     `runner.run_sil` does today);
   - the user chose a program file in the SIL options, saw its SHA-256
     and ticked that they trust it (today's flow).
3. **Nothing builds or runs by itself.** A scenario opened from a file
   that names a source folder does not build. The project shows
   **Not built**, a line of text and **Build**. The text is "This
   scenario names C code in `<folder>`. Build it only if you trust it."
   A project from another computer asks once, inline, before its first
   build.

   There is no build on a file change, on open or in the background.
4. **The command line is explicit consent.**
   `spacemissionstudio fil build` and `fil test` build and run. A CI
   job can pin the expected source hashes with `--expect-sources
   <build.json>`: the command refuses a snapshot whose hashes differ.
5. **No shell.** Every compiler call and every program start is a list
   of arguments for `subprocess.Popen`.

### 12.2 Isolation of the running program

| Measure | Linux | Windows |
|---|---|---|
| Separate process, own process group | Yes | Yes, its own job (below) |
| Working folder | The run folder in `<app data>/fil/runs/` | Same |
| Environment | Only `SMS_SIL_TOKEN`, `PATH` to the system folders, `TMPDIR` or `TEMP` to the run folder, `LANG` | Same, with `SystemRoot` |
| Standard input | Closed | Closed |
| Link to the simulation | `pipe:`: two inherited handles, no socket | `pipe:`: two inherited handles, no socket |
| Memory limit (default 1 GiB) | The harness sets `RLIMIT_AS`, `RLIMIT_CORE = 0` and `RLIMIT_NOFILE = 64` before `fil_*_init`. The harness is generated code, so the limit is in place before any user code runs | A Job Object (`ctypes`, no new dependency) with a memory limit and "kill on job close": the program ends when the app ends, even after an app crash |
| CPU time | `RLIMIT_CPU` at the run's step timeout times the steps, plus a margin | The Job Object's time limit |
| No network | **When the kernel allows it,** the app starts the program in a new user and network namespace (`unshare`). The namespace has no network, and the pipe needs none. Ubuntu 24.04 restricts such namespaces by default (`kernel.apparmor_restrict_unprivileged_userns`), so the app probes and reports the result | **No guarantee.** Windows has no per-process network block without administrator rights. The report says "network not blocked" |
| File system | Not restricted. The report says so | Not restricted. The report says so |

**The report states each measure that was in force** (a `NoteList` in
the summary: "Network: blocked (namespace)", "Network: not blocked",
"Memory limit: 1 GiB"). This follows the hard rule: never claim
compliance without evidence.

### 12.3 What the user is told

The **New Firmware Test** wizard and the User Manual say, in one short
paragraph: the code runs on this computer with your rights; the app
isolates the process and limits its memory, but it does not stop the
code from reading or writing your files; build only code that you
trust. The text is the same as the SIL page's trust text, extended.

### 12.4 Other risks

- **The compiler reads the user's files.** Only through the snapshot and
  the allowed flags (section 11.3).
- **A malicious scenario file** can name any folder. It cannot build
  or run it without the user (rule 3).
- **Path traversal** in a scenario's `folder` or `files`: each path is
  resolved and must stay inside the source folder; symbolic links that
  leave it are refused.
- **Output flooding:** the program's output is read in a thread, and
  only the last 4000 characters are kept (as `_Program.log_tail`).

---

## 13. Scenario and project file changes

### 13.1 What goes where

| Data | Where | Why |
|---|---|---|
| The firmware projects: interface, device, source folder, entry functions, flags, rate, plant, cases and limits | **Scenario file**, a new section `firmware` | The limits are mission requirements. The plant belongs to the spacecraft. It travels with the scenario, as `fsw_exports` does |
| The compiler that this computer uses | **App settings** (`QSettings`) | A path on one computer means nothing on another |
| Build folders, cache, runs | `<app data>/fil/` | Local and large |
| The last build of each project (key, program SHA-256, time) | Scenario file, `firmware.projects[].last_build` | The badge **Source changed** needs it after a reopen, as the export record does |
| Reports | The run store and the exports | As other results |

### 13.2 The new section

```json
"firmware": {
  "projects": [
    {
      "id": "rw-fw-1",
      "name": "Wheel controller",
      "interface": {"kind": "reaction_wheel", "version": 1},
      "spacecraft": "sat-1",
      "devices": ["rw1", "rw2", "rw3", "rw4"],
      "rate_hz": 100.0,
      "source": {
        "folder": "../wheel_fw",
        "include": ["src/**/*.c", "include/**/*.h"],
        "exclude": [],
        "entry": {"init": "fil_rw_init", "reset": "fil_rw_reset", "step": "fil_rw_step"},
        "include_dirs": ["include"],
        "defines": {"SIMULATION": "1"},
        "c_standard": "c11",
        "warnings": "embedded",
        "warnings_as_errors": false,
        "extra_flags": []
      },
      "plant": {"kt_Nm_per_A": 0.02, "ke_V_s_per_rad": 0.02, "winding_resistance_ohm": 2.0},
      "cases": [
        {"id": "RW-02", "title": "Torque step", "requirement": "WHL-REQ-012",
         "kind": "bench", "duration_s": 3.0, "profile": [], "dispersions": [],
         "criteria": [{"metric": "rise_time", "signal": "motor_torque_Nm",
                       "comparator": "<=", "limit": 0.05, "unit": "s"}]}
      ],
      "last_build": {"key": "", "program_sha256": "", "time": ""}
    }
  ]
}
```

- **`folder`** is relative to the scenario file when it is inside the
  scenario's folder or a sibling of it. Else it is absolute. The export
  record `fsw_exports[].path` is always absolute, because an export is
  an output. A source folder is an input, so a relative path lets the
  scenario and its code move together.
- **`devices`** names the scenario's wheels (`actuators[].name`). An
  empty list means each wheel of the spacecraft.
- **Plant values that equal their default are not written,** so a
  later change of a default shows in the app as "default".
- **The attitude flight-software project** has `"interface": {"kind":
  "attitude_fsw", "version": 1}`, no `plant`, and cases of the kind
  `closed_loop` only.

### 13.3 The schema step

- `CURRENT_SCHEMA_VERSION` goes from 9 to 10 (`schema/scenario.py`), or
  to the next free number when FIL-11 starts.
- **The migration** from 9 adds nothing: an empty `firmware` section is
  not written. Every older file opens. A file of version 10 without
  `firmware` is equal to the same file of version 9, except the number.
- **The golden files stay byte-identical:** they hold results, and a
  scenario without `firmware` runs as before.
- `schema/field_help.json`, the JSON page's schema and the ICD's
  scenario section get the new fields (FIL-11).
- The project file (`project_file.py`, version 1) does not change.

---

## 14. How it fits the transparency work

FIL starts after R2, so it can use what R1 and R2 give:

| Transparency part | How FIL uses it |
|---|---|
| **Build journal** (TR-88, `engine/build_journal.py`) | The motor drive, the encoder and the wheel in a FIL run record each attribute with its source: a `firmware.projects[].plant` field, a wheel parameter, or a default |
| **Pipeline** (R2, Run › **Pipeline**) | The FIL device task is a lane. The firmware process is a node of the kind "external program", with its SHA-256 and its build key. The ports are its connections |
| **Series lineage** (`engine/lineage.py`) | A new producer kind `external_program`: the program's SHA-256, the port and the field. The drive's series have the producer `sms_module` |
| **Traces** (`engine/trace.py`, `engine/equations.py`) | Each metric and each verdict is a trace with the equation `fil.<metric>`. **How was this computed?** works on the **Report** tab |
| **Provenance** (`engine/results.py`, `provenance.json`) | A `firmware` block: the interface and version, the build key, the program and source hashes, the compiler, the changed dynamics step, the isolation measures in force |
| **`trace.json` and the calculation report** | The FIL report embeds the traces of its verdicts |
| **Script export** (R3) | Not in phase 1. A script cannot rebuild the user's code. It can name the program by its SHA-256 (open question Q6) |

---

## 15. The later phases

Each later device is one interface with its own version, plant, cases
and slices. The order is the owner's. The sizes are coarse.

### 15.1 Devices

| Phase | Device | Firmware in | Firmware out | Plant (Basilisk 2.12.0 where it exists) | Size |
|---|---|---|---|---|---|
| P2a | Magnetorquer | Dipole command [A*m^2], measured field [T], bus [V] | PWM duty and polarity per rod [-], coil current set point [A] | Coil RL and PWM average (SpaceMissionStudio), `MtbEffector`; the field from `magneticFieldWMM` | M (40 h) |
| P2b | Thruster valve timing | On-time command [s] (`THRArrayOnTimeCmdMsgPayload`), valve state | Valve open and close times [ns] within a step | `thrusterDynamicEffector` (on and off ramps, minimum impulse bit) | M (40 h) |
| P2c | Sun sensor processing | Cell currents [A] or ADC counts | Sun vector [-], validity | `coarseSunSensor` array; reference `cssWlsEst` | M (24 h) |
| P2d | Magnetometer processing | Raw counts per axis | Calibrated field [T] | `magnetometer` (`TAM`) with its noise and bias | S (16 h) |
| P2e | IMU processing | Raw rate and acceleration counts | Rate [rad/s], acceleration [m/s^2] | `imuSensor` | S (16 h) |
| P2f | Star tracker handling | Quaternion and validity frames | Attitude [-] with checks | `starTracker` | S (16 h) |
| P2g | Battery and solar charge control | Cell voltages [V], currents [A], temperature [degC] | Charge current set points [A], array switch states | `simpleBattery`, `simpleSolarPanel`; **a bus voltage model is new** (SpaceMissionStudio's) | L (60 h) |
| P2h | Heater control | Temperatures [degC] | Heater duty [-] | The thermal model in `thermal/` (node network); it must run in the device task | M (40 h) |
| P2i | Data handling | Packets in, storage state | Packets out, storage commands | The data ledger and downlink gate (`engine/data_handling.py`) | M (48 h) |

### 15.2 Shared work for the later devices

- An interface wizard page per device; the cases' library per device.
- Several devices of different kinds in one run (one device task per
  rate).

### 15.3 Embedded-realism options

| Option | What it does | Size |
|---|---|---|
| **32-bit build** | Builds the firmware a second time for `x86-linux-musl` (zig) or with `-m32`, and runs the cases with it. Shows differences in integer sizes and pointer arithmetic | M (24 h) |
| **Fixed-point checks** | Treats `-Wconversion` and `-Wdouble-promotion` findings as a separate report section; an option "no floating point": a compile for an Arm target without an FPU that lists each software floating-point helper the code calls (compile only, no run) | M (24 h) |
| **Step-time budget** | A host-to-target scale factor that the user sets, applied to the program's own step time; the deadline then drops steps as the device would; the code size (`.text`) of a target build | M (24 h) |
| **Fault injection** | Plant faults on a schedule: encoder off or stuck (Basilisk's signal states), current sensor bias, bus brown-out, more friction, a seized wheel; input faults: frozen, dropped or corrupted commands, bit flips in an input | M (40 h) |
| **Bus frame encoding** | The command arrives as the bytes of a frame (CAN, UART with CRC, CCSDS space packet) and the firmware's parser decodes it; contract version 2 for variable-length ports | L (56 h) |

---

## 16. Risks

| Risk | Effect | What reduces it |
|---|---|---|
| zig's first compile builds its C runtime: about 25 s on Linux (FIL-03, section 10.6) | The first build feels slow | A job with the text "Preparing the bundled compiler (first use)"; FIL-03 measures it; the cache stays |
| The cut zig tree misses a file | The bundled compiler fails on some code | FIL-03 compiles the reference firmware and the probe with the cut tree on both CI platforms |
| zig changes its `cc` behaviour | A build breaks after a zig update | Pinned version, probe, and the full FIL suite before a new pin |
| The dynamics step at the device period makes closed-loop runs long | A 10-minute manoeuvre at 1 kHz is 600 000 steps | The run-time estimate before the run; bench cases for the fast loops; the closed loop at 100 Hz by default |
| The host's step time is not the device's | A user reads it as the device's | The report names the host CPU and says "host time"; the scale factor comes in 15.3 |
| User code is not deterministic | Cases give different results | The determinism check (section 9.7) |
| No network block on Windows and on restricted Linux | Malicious code can use the network | Rule 2 and 3 of section 12.1; the report says what was in force |
| Antivirus software on Windows holds a newly built program | The first start times out | A first-start timeout of 60 s for app-built programs; a note in the User Manual |
| The motor model is too simple for some wheels (no commutation ripple, no temperature drift) | A firmware passes here and fails on the board | The report lists the plant's assumptions; later versions of the plant are a plant parameter, not an interface version |
| The size of the installers | +46 MB to +51 MB | The cut tree; open question Q2 |

---

## 17. Open questions

The owner answered each question on 2026-12-11: "go with your
recommendations". Each proposal below is now the decision.

| No. | Question | Proposal | The owner (2026-12-11) |
|---|---|---|---|
| Q1 | The dependency rule says "in the `gui` extra". May the compiler be in the installers only, and not in a pip extra? | Yes: installers only. Pip users use their own compiler | Yes, as proposed |
| Q2 | Is +10 % to +13 % installer size acceptable? | Yes for the cut tree. Else a separate download with consent, as the reference data (this breaks "offline" for that part) | Yes, as proposed |
| Q3 | May the Linux tree leave out glibc and build static musl programs? | Yes: no LGPL file ships, and the program needs no system C library | Yes, as proposed |
| Q4 | Must the wheel firmware run in the same run as the user's own attitude flight software (two programs at once)? | Yes, as slice FIL-19's second step, after the bench is stable | Yes, as proposed |
| Q5 | A default rate of 100 Hz and a range of 10 Hz to 10 kHz? | Yes | Yes, as proposed |
| Q6 | Can a Python script export (R3) name a firmware program? | By SHA-256 and build key only; the script does not build C code | Yes, as proposed |
| Q7 | The project name "Firmware" in the app, or "Firmware in the loop"? | **Firmware** for the tab; "firmware in the loop (FIL)" in the documents | Yes, as proposed |

---

## 18. Draft decisions

These were the drafts. Slice FIL-01 put them into `docs/DECISIONS.md`
(2026-12-11). That file is now their record.

| ID | Decision | Why |
|---|---|---|
| **FIL-1** | **Compiler:** the user's choice, then a compiler that the app finds (Linux: `$CC`, `cc`, `gcc`, `clang`; Windows: MSVC through `vswhere.exe`, `clang-cl`, `clang`, `gcc`), each checked with a probe; then `zig cc` (pinned, 0.17.1 or newer at FIL-03), cut to the host target, in the `.deb` and `setup.exe` only. TinyCC (LGPL-2.1) and MinGW-w64 GCC (GPL-3.0) are excluded. LLVM's own release is not chosen: it has no C library on either platform. llvm-mingw is the fallback if zig fails FIL-03 | Only zig compiles hosted C on both platforms with nothing else installed; MIT; measured +46 MB and +51 MB (xz) |
| **FIL-2** | **Process model:** user code runs only in its own process, one process per device instance, behind the generated harness; never in the app, never through `ctypes`. Timeouts, deadlines and kills as the SIL contract; a case result is Passed, Failed or Error | Crash and hang isolation; true to hardware, where each device has its own controller and its own static memory |
| **FIL-3** | **Contract:** device interfaces are port profiles over SIL contract version 1 (message types `fil.<device>.v<N>.<Kind>`). FIL adds the address `pipe:`. No new frame type. Version 2 is reserved for several rates, variable-length ports and fault frames | Reuse, not a second protocol; old exports keep running |
| **FIL-4** | **Interfaces as data:** one Python definition per device and version generates the C header, the stub, the glue and the ICD. A change of a struct's layout, a unit or a meaning makes a new version; old versions stay | One source of truth; the layout hash check finds a mismatch |
| **FIL-5** | **Units and types:** SI engineering units in `float`, the unit as a name suffix, raw counts where the device gives counts (the encoder), fixed-width types only, no padding | Embedded C practice; the same layout on 32-bit and 64-bit targets |
| **FIL-6** | **Where in the app:** **Reports › Firmware**. Test suites run from the page (like an analysis's **Compute**). A closed-loop run is a **Run** in **SIL** mode, which lists the app's builds | ux-audit U-18: one **Run** for the scenario |
| **FIL-7** | **Builds** read a hashed snapshot in a sandbox folder, never the user's folder; refused flags; warnings are findings; a build key reuses an identical build | No mismatch between a source and its program; no build in a user folder |
| **FIL-8** | **Trust:** the app runs a program only when it built it (hash checked before the start) or the user chose it with today's SIL trust confirmation. Nothing builds on open, on a file change or in the background | "The app never runs code it did not build from the user's chosen folder without saying so" |
| **FIL-9** | **Files:** a scenario section `firmware` with a schema step (9 to 10, or the next free number) and an empty migration. The compiler choice is an app setting. The project file does not change | Limits are requirements and travel with the scenario; compiler paths are per computer |
| **FIL-10** | **Wheel plant:** Basilisk's `reactionWheelStateEffector` and `encoder` as configured from the scenario's wheel; SpaceMissionStudio's own motor drive `SysModel` (RL winding with back-EMF, exact step solution, bus headroom, current sensor). Bus voltage is a parameter or a profile in phase 1 | Basilisk has no electrical motor model; the framework is not changed; the firmware meets the same wheel as the normal run |
| **FIL-11** | **Timing:** a device task at the device rate; one step of latency from input to actuation; in bench and closed-loop runs the run copy's dynamics step is the device period, and the flight-software period must be an integer multiple of it | Basilisk integrates the wheel at the dynamics rate |
| **FIL-12** | **Isolation:** the harness sets its own resource limits before user code (Linux); a Job Object with kill on close (Windows); the pipe transport; a network namespace when the kernel allows it; the report lists the measures in force | Honest isolation that needs no administrator rights and no new dependency |

---

## 19. The slice plan

The slices follow the format of `BACKLOG.md`. Each is about 8 h or less.
The text below is the proposed `BACKLOG.md` section. Slice FIL-01 put
it into `BACKLOG.md` (2026-12-11), under `## Next release`, after the
transparency items. That file is now its record.

`BACKLOG.md` is a record that keeps its own form
(`docs/developer/writing-style.md`): seven short fields per item. So
the writing check does not read the proposed text between the markers
below.

<!-- check-writing: off -->

### Firmware in the loop, phase 1 (about 184 h)

- **FIL-01: Records of the design.** About 2 hours. After: TR-R2-22.
  Goal: The decisions FIL-1 to FIL-12 in `docs/DECISIONS.md`, this
  section in `BACKLOG.md`, the design document's status set to
  accepted, the document in the Developer Guide's PDF. Files:
  `docs/DECISIONS.md`, `BACKLOG.md`, `scripts/build_pdf_docs.py`,
  `docs/developer/firmware-in-the-loop-design.md`. Tests:
  `tests/test_writing_style.py`. Done when: the checks of `CLAUDE.md`
  pass; the owner's answers to Q1 to Q7 are recorded.

- **FIL-02: Compiler finder.** About 8 hours. After: FIL-01. Goal: Find
  and identify the compilers of section 10.1 in a worker, with the
  probe; keep the result per path and modification time; the
  **Settings** choice. Files: `fil/compilers.py`, `gui/settings_page.py`.
  Tests: `tests/test_fil_compilers.py` with fake compilers (scripts on
  a temporary `PATH`) for GCC, Clang, MSVC and zig output; the MSVC
  path on the Windows runner. Done when: the tests above pass; the
  MSVC detection time on the Windows runner is in the decisions.

- **FIL-03: Spike: the bundled compiler.** About 8 hours. After:
  FIL-01. Goal: Measure zig (pinned) on Linux and Windows CI: the first
  and the later compile times of the probe and of a 2000-line C file,
  with the full and the cut tree; the licence-clean musl tree; the
  licence list of each file kept. Files: `scripts/fil_compiler_spike.py`,
  `docs/developer/firmware-in-the-loop-design.md` (section 10, the
  numbers). Tests: none (a spike). Done when: the numbers are in the
  design and in a decisions entry, with the owner's answer to Q2 and
  Q3.

- **FIL-04: Build pipeline core.** About 8 hours. After: FIL-02. Goal:
  Snapshot with hashes and limits, the command lines for GCC, Clang,
  MSVC and zig, the flag profiles, the refused flags, parallel
  compiles with time limits and cancel, the build key and the cache.
  Files: `fil/build.py`, `fil/flags.py`. Tests:
  `tests/test_fil_build.py`: a build with the system compiler, a refused
  flag, a cancel, a reused build, a path that leaves the folder. Done
  when: the tests above pass; golden files unchanged; CHANGELOG and
  decisions updated.

- **FIL-05: Findings and the build record.** About 6 hours. After:
  FIL-04. Goal: Read the GCC, Clang and MSVC diagnostics into findings;
  write `build.json`. Files: `fil/diagnostics.py`, `fil/build.py`.
  Tests: `tests/test_fil_diagnostics.py` with recorded compiler output
  of each kind. Done when: the tests above pass; the ICD describes
  `build.json`.

- **FIL-06: The pipe transport.** About 8 hours. After: FIL-01. Goal:
  The address `pipe:` on both sides; the harness moves the frame
  handles away from standard input and output before user code;
  `SIL_CONTRACT.md` section 2 gets the row. Files:
  `fsw_export/templates/fsw_transport_pipe.c`,
  `fsw_export/templates/SIL_CONTRACT.md`, `sil/transport.py`. Tests:
  `tests/test_sil_transport.py`: a session over a pipe with a program
  that prints to its standard output; the existing contract tests pass
  unchanged. Done when: the tests above pass; old exports still run
  over sockets.

- **FIL-07: The process guard.** About 8 hours. After: FIL-06. Goal:
  The harness's resource limits (Linux), the Job Object (Windows), the
  clean environment, the network namespace probe, and the result in
  the run record. Files: `fil/guard.py`,
  `fsw_export/templates/fsw_host.c`. Tests: `tests/test_fil_guard.py`
  with small C programs built in the test: one that crashes, one that
  hangs, one that allocates without end, one that writes 100 MB of
  output. Each gives an Error with the right reason, and the test
  process lives on. Done when: the tests above pass on Linux and
  Windows CI.

- **FIL-08: Your own attitude flight software, built in the app.**
  About 8 hours. After: FIL-04, FIL-06. Goal: Generate the adapter part
  of the export into the sandbox, add the user's sources, build
  `fsw_adapter_host`, and run it with the existing SIL runner; an
  app-built program needs no trust tick, a picked one still does. Files:
  `fil/attitude.py`, `fsw_export/generate.py` (the adapter part as a
  function), `sil/runner.py`, `cli.py` (`fil build`). Tests:
  `tests/test_fil_attitude.py`: template 06 with a user folder that
  wraps the exported modules gives zero residuals. Done when: the tests
  above pass; golden files unchanged.

- **FIL-09: The Firmware tab.** About 8 hours. After: FIL-05. Goal:
  **Reports › Firmware** with the project list, the badges, the empty
  state, the tabs **Source**, **Build**, **Tests**, **Report**, and the
  build job in the status bar. Files: `gui/firmware_page.py`,
  `gui/reports_area.py`, `gui/actions.py`. Tests:
  `tests/gui/test_firmware_page.py`, `tests/gui/test_design_rules.py`,
  `tests/gui/test_shell_reachability.py`. Done when: the tests above
  pass; the new contrast pairs are in `tokens.CONTRAST_PAIRS`; no
  action of the GUI waits over 50 ms.

- **FIL-10: The New Firmware Test wizard.** About 8 hours. After:
  FIL-09, FIL-11. Goal: The four steps of section 5.2 and **Create
  Starter Files** (never overwrites). Files: `gui/firmware_wizard.py`.
  Tests: `tests/gui/test_firmware_wizard.py`. Done when: the tests
  above pass; the starter files build with the system compiler.

- **FIL-11: The scenario section `firmware`.** About 8 hours. After:
  FIL-01. Goal: The dataclasses, the validation, the schema step and
  the migration of section 13. Files: `schema/scenario.py`,
  `schema/field_help.json`, `compliance/docs/ICD.md`. Tests:
  `tests/test_schema_migration.py` (each older version opens),
  `tests/test_fil_schema.py`. Done when: the tests above pass; golden
  files unchanged; the compliance generators leave `compliance/docs`
  unchanged after their run.

- **FIL-12: The interface framework.** About 8 hours. After: FIL-01.
  Goal: The data model of section 7.1 and the generators of the
  header, the stub, the glue and the interface ICD. Files:
  `fil/interfaces/__init__.py`, `fil/codegen.py`,
  `fil/templates/`. Tests: `tests/test_fil_interfaces.py`: a test
  interface; the header compiles with `-Werror -pedantic`; the layout
  hashes agree with `fsw_export.model.layout_hash`. Done when: the
  tests above pass.

- **FIL-13: The reaction-wheel interface, version 1.** About 6 hours.
  After: FIL-12. Goal: The signals of section 8.2 as data; the generated
  files kept as golden text. Files:
  `fil/interfaces/reaction_wheel.py`. Tests:
  `tests/test_fil_interfaces.py`: no padding on `-m32` and `-m64`; the
  ICD lists each signal with its unit. Done when: the tests above pass.

- **FIL-14: The wheel's motor drive.** About 8 hours. After: FIL-13.
  Goal: The `SysModel` of section 8.4 (off, voltage, current modes; the
  exact RL step; the bus headroom; the current sensor; the encoder
  count). Files: `fil/plants/wheel_drive.py`. Tests:
  `tests/test_fil_wheel_drive.py`: the step response against the
  analytic solution within 1e-12 relative; with `L = 0`, `k_e = 0` and
  no limits, the torque equals `motorVoltageInterface`'s with the gain
  `k_t / R`. Done when: the tests above pass.

- **FIL-15: The wheel bench.** About 8 hours. After: FIL-07, FIL-14.
  Goal: The bench simulation of section 8.5 with the device task, one
  session per wheel through `sil.session.SimulationSide` and the
  interface's ports; the test worker process. Files: `fil/bench.py`,
  `fil/device_bridge.py`. Tests: `tests/test_fil_bench.py` with a C
  firmware built in the test. Done when: the tests above pass; a crash
  of the firmware is an Error and the worker lives on.

- **FIL-16: Cases, profiles and metrics.** About 8 hours. After:
  FIL-15. Goal: The case model of section 9.1, the profiles, the metric
  library of section 9.2 with a trace per metric and the equations in
  the catalogue. Files: `fil/cases.py`, `fil/metrics.py`,
  `engine/equations.py`. Tests: `tests/test_fil_metrics.py` on series
  with known answers. Done when: the tests above pass; each metric has
  its catalogue entry and its anchor in `docs/models/`.

- **FIL-17: The standard wheel cases and two reference firmwares.**
  About 8 hours. After: FIL-16. Goal: RW-01 to RW-11 with their default
  limits; a reference firmware in C that passes each; a broken one (a
  sign error, no current limit, no timeout) that fails RW-03, RW-08 and
  RW-10. Files: `fil/library/reaction_wheel.py`,
  `tests/data/fil/rw_reference/`, `tests/data/fil/rw_broken/`. Tests:
  `tests/test_fil_rw_cases.py`. Done when: the tests above pass on
  Linux and Windows CI.

- **FIL-18: The report and the evidence.** About 8 hours. After:
  FIL-17. Goal: `fil_report.json`, the offline HTML, the CSV files, the
  **Report** tab, **Export Evidence...**. Files: `fil/report.py`,
  `gui/firmware_report.py`, `compliance/docs/ICD.md`. Tests:
  `tests/test_fil_report.py`, `tests/gui/test_firmware_page.py`. Done
  when: the tests above pass; the HTML has no network reference.

- **FIL-19: The closed loop.** About 8 hours. After: FIL-18, FIL-08.
  Goal: The firmware on the scenario's wheels in a SIL run: the plant
  between `rwMotorTorque` and the wheels, the run copy's step, the
  run-time estimate, case RW-12; then the wheel firmware together with
  the user's attitude flight software (Q4). Files: `sil/runner.py`,
  `fil/device_bridge.py`. Tests: `tests/test_fil_closed_loop.py` on
  template 06 with the reference firmware. Done when: the tests above
  pass; a normal run and a normal SIL run are unchanged (golden files).

- **FIL-20: Monte Carlo of bench cases.** About 8 hours. After: FIL-17.
  Goal: Dispersions of the plant, a process per run or a reset per
  run, the state-across-reset check, the determinism check, the
  statistics per criterion. Files: `fil/monte_carlo.py`. Tests:
  `tests/test_fil_monte_carlo.py`: a firmware with a static counter
  that is not reset gives the finding. Done when: the tests above pass.

- **FIL-21: The command line.** About 6 hours. After: FIL-18. Goal:
  `spacemissionstudio fil build`, `fil test` (`--out`, `--case`,
  `--expect-sources`) and `fil report`; exit status 5 when a case
  fails, as `sil --max-error`. Files: `cli.py`. Tests:
  `tests/test_cli_fil.py`. Done when: the tests above pass; the User
  Manual's command list has them.

- **FIL-22: The compiler in the installers.** About 8 hours. After:
  FIL-03. Goal: The pinned, hashed, cut zig tree in the `.deb` and in
  `setup.exe`; its licence texts; the installer sizes measured. Files:
  `packaging/build_deb.sh`, `packaging/windows/spacemissionstudio.iss`,
  `packaging/constraints-hashes.txt`, `docs/THIRD_PARTY_ASSETS.md`,
  `THIRD_PARTY_NOTICES`. Tests: `packaging/release_check.py`; the
  install test of the release workflow builds the reference firmware
  with the bundled compiler. Done when: the measured sizes are in the
  decisions; the licence workflow passes.

- **FIL-23: The transparency hooks.** About 8 hours. After: FIL-19.
  Goal: Section 14: the build journal of the plant, the lineage kind
  `external_program`, the pipeline node, the `firmware` provenance
  block. Files: `engine/lineage.py`, `engine/pipeline.py`,
  `engine/results.py`, `fil/bench.py`. Tests:
  `tests/test_lineage.py`, `tests/test_build_journal.py`. Done when: the
  tests above pass; golden files unchanged.

- **FIL-24: The User Manual.** About 6 hours. After: FIL-21. Goal: The
  section "Testing your own firmware" with the workflow, the wheel
  interface, the cases, the security text; a tutorial with the
  reference firmware. Files: `USER_MANUAL.md`,
  `docs/user-manual/firmware-in-the-loop.md`, `help/`. Tests:
  `tests/test_writing_style.py`, `python scripts/sync_help.py`. Done
  when: the tests above pass.

- **FIL-25: Phase 1 acceptance.** About 6 hours. After: FIL-24, FIL-22,
  FIL-23. Goal: An end-to-end GUI test from **New Firmware Test...** to
  **Export Evidence...**; the screenshots; the measured build and step
  times in the User Manual. Files: `tests/gui/test_firmware_end_to_end.py`,
  `scripts/capture_ui_screens.py`. Tests: the test above. Done when: the
  checks of `CLAUDE.md` pass; the screenshot differences are noted.

### Firmware in the loop, later phases (coarse; each splits into slices of about 8 h when it starts)

- **FIL-30: Magnetorquer PWM.** About 40 hours. After: FIL-25. Goal:
  Section 15.1, P2a. Files: `fil/interfaces/magnetorquer.py`,
  `fil/plants/mtb_drive.py`. Tests: interface, plant and cases. Done
  when: the cases run with a reference firmware.
- **FIL-31: Thruster valve timing.** About 40 hours. After: FIL-25.
  Goal: P2b. Files: `fil/interfaces/thruster_valve.py`. Tests: as
  FIL-30. Done when: as FIL-30.
- **FIL-32: Sensor processing.** About 72 hours. After: FIL-25. Goal:
  P2c to P2f, one interface each, in that order. Files:
  `fil/interfaces/`. Tests: each against its Basilisk reference module.
  Done when: each interface has its cases.
- **FIL-33: Battery and solar charge control.** About 60 hours. After:
  FIL-25. Goal: P2g, with a bus voltage model. Files:
  `fil/plants/power_bus.py`. Tests: as FIL-30. Done when: as FIL-30.
- **FIL-34: Heater control.** About 40 hours. After: FIL-25. Goal: P2h.
  Files: `fil/interfaces/heater.py`, `thermal/`. Tests: as FIL-30. Done
  when: as FIL-30.
- **FIL-35: Data handling.** About 48 hours. After: FIL-25. Goal: P2i.
  Files: `fil/interfaces/data_handling.py`. Tests: as FIL-30. Done
  when: as FIL-30.
- **FIL-40: 32-bit and fixed-point checks.** About 48 hours. After:
  FIL-25. Goal: Section 15.3, the first two rows. Files: `fil/build.py`,
  `fil/report.py`. Tests: a firmware with an `int` overflow on 32 bits.
  Done when: the report shows the 32-bit results next to the 64-bit
  ones.
- **FIL-41: Step-time budget.** About 24 hours. After: FIL-25. Goal:
  The scale factor, the deadline, the target code size. Files:
  `fil/report.py`. Tests: `tests/test_fil_budget.py`. Done when: the
  budget criterion is in the library.
- **FIL-42: Fault injection.** About 40 hours. After: FIL-25. Goal:
  Plant and input faults on a schedule. Files: `fil/faults.py`. Tests:
  each fault kind. Done when: the wheel library has fault cases.
- **FIL-43: Bus frame encoding.** About 56 hours. After: FIL-42. Goal:
  CAN, UART and space-packet frames as ports; SIL contract version 2
  where needed. Files: `fil/frames.py`, `SIL_CONTRACT.md`. Tests: the
  contract tests of both versions. Done when: version 1 programs still
  run.

<!-- check-writing: on -->

**Totals:** phase 1 about 184 h (about 212 h with 15 % contingency).
Later phases about 508 h, coarse.

---

**Next:** [Developer guide](README.md) ·
[Transparency, part 2](transparency-design.md) ·
[Decisions](../DECISIONS.md)
