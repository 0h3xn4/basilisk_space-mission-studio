# NEPTUNE as a second orbit propagator: design and milestone plan

This is the Phase 1 design for the brief
[`NEPTUNE_BRIEF.md`](NEPTUNE_BRIEF.md) (owner, 2026-12-09). It follows the
pattern of the user-interface overhaul plan
([`../ui/UI_OVERHAUL_PLAN.md`](../ui/UI_OVERHAUL_PLAN.md)). Phase 1 adds
no production code, no schema change and no dependency. Phase 2 starts
only after the owner approves this design in writing.

**Status: parked by the owner on 2026-12-09. Phase 1 finished; Phase 2
not approved and not started. The questions of section 14 are open.**

Two findings stop the plan as the brief wrote it. Read section 0 first.
Section 0.1 records three owner decisions that came after the brief
(2026-12-09).

**Contents**

0. [Summary for the gate](#0-summary-for-the-gate)
1. [What was read, built and measured](#1-what-was-read-built-and-measured)
2. [The brief's facts, checked](#2-the-briefs-facts-checked)
3. [Architecture](#3-architecture)
4. [The binding and crash safety](#4-the-binding-and-crash-safety)
5. [Mapping of settings and conventions](#5-mapping-of-settings-and-conventions)
6. [Result series of a NEPTUNE run](#6-result-series-of-a-neptune-run)
7. [Schema changes and migration](#7-schema-changes-and-migration)
8. [Covariance](#8-covariance)
9. [Cross-check](#9-cross-check)
10. [Build, bundling and licences](#10-build-bundling-and-licences)
11. [Test plan and the first measured numbers](#11-test-plan-and-the-first-measured-numbers)
12. [Milestones](#12-milestones)
13. [Risks](#13-risks)
14. [Questions for the owner](#14-questions-for-the-owner)
15. [Decisions taken without asking](#15-decisions-taken-without-asking)
16. [What was not verified](#16-what-was-not-verified)

## 0. Summary for the gate

**Status: parked by the owner on 2026-12-09.** Phase 1 finished; Phase
2 not approved and not started. The questions of section 14 are open.
The backlog keeps the feature under "Later" (`BACKLOG.md`).

**Recommendation.** Add NEPTUNE through a thin Fortran wrapper with C
bindings, built by SMS against the unmodified NEPTUNE library. Load the
library only in a worker process, never in the GUI process. The
prototypes show that the approach works and is fast. Two items stop
the plan until the owner decides:

1. **Crash safety needs a worker process (section 4.2).** A Fortran
   `stop` in the library ends the whole process with exit code 0. In the
   GUI process this closes SpaceMissionStudio without a message. SMS
   runs a simulation in a `QThread` of the GUI process today
   (`gui/run_worker.py:93`).

   So the library goes into a spawned worker process. The brief allows
   this, but asks to hear it at the gate. The call stays in-process from
   NEPTUNE's view: the worker loads the library and calls it directly.
   It does not run `neptune-sa`.
2. **Licences block or cannot be decided (section 10.4).**
   - `src/alt2gph.f90` carries the NRLMSIS 2.0 licence (NRL-SOF-014-1):
     "academic, non-commercial, purposes only". NEPTUNE's CMake file
     always compiles it into `libneptune`, also when MSIS 2.0 is off.
     No other object file calls it. An SMS build can leave it out
     without a change to any NEPTUNE file (question Q2).
   - The licence of the code that SMS needs most cannot be determined
     from here: NRLMSISE-00 (`nrlmsise00.f`), JB2008 (`JB2008.for`),
     HWM07 and the apex code. These files have no licence text, and the
     publishers' web sites were not reachable from this environment. The
     same is true for the gravity fields, FES2004, the ESA activity files
     and the JPL-derived Sun and Moon tables (section 10.4).

   The brief says: do not bundle an item whose licence cannot be
   determined, stop and report. This plan does that. Q3 asks the owner
   to read the publisher pages listed in section 10.4, or to allow
   these hosts for a later session.

**What works (prototypes, Linux x86_64).**

- NEPTUNE builds from the owner's fork at `9c4b4ca` (OD-3) and at the
  tag `v2026-06-30` with gfortran 13.3. Both cross-compile for Windows
  x86_64 (mingw-w64), and the fork also for Linux aarch64.
- A 200-line Fortran wrapper (`bind(C)`) and Python `ctypes` drive it.
- **Two-body:** 1.5 cm from the analytical Kepler solution after 1 day
  at the recommended tolerances.
- **Basilisk against NEPTUNE, 1 day, 500 km, 51.6°.** NEPTUNE gets
  the GGM03S coefficients. At degree 20 the difference is 17.3 m
  along-track, 0.10 m radial and 2 mm cross-track. The along-track value is the different
  Earth gravitational parameter (17.96 m predicted analytically). The
  Sun and Moon effect agrees to 0.3 mm. Section 11 has every number.
- **Covariance:** σ agrees with the analytical state transition matrix
  to 9.6 × 10⁻⁵ (two-body, 6 h). It agrees with a 400-sample Monte Carlo
  batch within the sampling error (ratios 0.997, 1.036, 1.016; the
  sampling error is about 3.5 %).
- **Performance:** a 7-day run with degree 20, drag, Sun, Moon and SRP
  takes 1.4 s with NEPTUNE and 10.0 s with Basilisk.

**What does not yet agree.** Drag: NEPTUNE's drag effect is 1.7 %
larger with the same space-weather file. SRP: the periodic terms agree
to 0.4 %, the along-track residual of 1 day does not (10.6 m against
13.6 m). Both differences need attribution in M2 before a cross-check
can be released (section 11.4).

### 0.1 Owner decisions added after the brief (2026-12-09)

The coordinating session relayed these decisions during Phase 1. They
add to brief sections 3 and 6.6. The plan follows them.

| # | Decision | Where in this plan |
|---|---|---|
| OD-1 | NEPTUNE ships **precompiled and fully integrated**. Users never compile. CI builds NEPTUNE from the pinned source once per platform. The compiled library, the Fortran runtime libraries and the data files go into every distribution. No compiled binary is committed to the repository. | 10.5, 10.6, 12 |
| OD-2 | The pip wheel includes NEPTUNE. SMS moves from one wheel for all platforms to **platform wheels**: at least Linux x86_64 and Windows x86_64. Linux aarch64 is evaluated. A source install without the library still works, with NEPTUNE disabled and a reason. | 10.6, 12 |
| OD-3 | NEPTUNE comes from the owner's fork `https://github.com/0h3xn4/neptune_forked` at commit **`9c4b4cae0bc82c038c2a8a6c0259f3c2b8a760cc`**, unmodified. This is upstream's head after the tag `v2026-06-30`; it adds the Moon reference system. The owner chose this commit. | 1, 2, 10.1 |

**The effect of OD-3 on the measurements.** Phase 1 first measured at
the tag `ecc0328`. After OD-3, NEPTUNE was built again from the fork at
`9c4b4ca` (with libslam `f3d0484`), and the prototypes ran again. Every
two-body, Basilisk, covariance, Monte Carlo and crash number of section
11 is the same at `9c4b4ca` to the last printed digit (1 mm).

The wrapper needed no change. Only the fidelity test against `neptune-sa`
(11.1) was measured at the tag only: the input file format of
`neptune-sa` changed at `9c4b4ca` (section 10.1). M1 measures it again.

## 1. What was read, built and measured

| Item | Value |
|---|---|
| SMS commit read | `develop` at `03b1b99` (2.24.0); the branch of this plan starts at `8202f2f` |
| NEPTUNE source | the owner's fork `0h3xn4/neptune_forked` (OD-3); upstream `Space-Systems/neptune` for the comparison |
| NEPTUNE pinned commit | `9c4b4cae0bc82c038c2a8a6c0259f3c2b8a760cc` (2026-07-01, version `1.2.0-release`) |
| NEPTUNE release tag (measured first) | `v2026-06-30` = `ecc03287b10bb3a4a5d8b22f8e9113473e519ca1` (upstream only; the fork has no tags) |
| libslam at `9c4b4ca` | `f3d0484bede85ec12457b457bc1c6dce4e3cef36` (upstream `Space-Systems/libslam`) |
| libslam at the tag | `d72897534332ad8e45968de3c251bd654e9c92d6` |
| OPI at both | `72f9a63bd89bb27ef75f3fc823341611c7d0a474` (tag `OPI-2015`); not used |
| pFUnit at `9c4b4ca` | `26ac761630dd3012081d67ce03ee99bff2dbe8d9`; not used, not fetched |
| Linux toolchain | gfortran 13.3.0 (Ubuntu 24.04), CMake 3.28.3 |
| Windows toolchain (cross) | mingw-w64 gfortran 13.2.0 (posix threads) |
| Linux aarch64 toolchain (cross) | aarch64-linux-gnu gfortran 13; runs with `qemu-aarch64` |
| Python | 3.14 with Basilisk 2.12.0 (`/opt/sms-venv`) |
| Build and work folder | `/tmp/neptune-build` (outside the repository) |
| Prototype code | branch `scratch/neptune-prototype` (scratch, never merged) |

The clones of upstream NEPTUNE, of the owner's fork, and of the
submodules libslam and OPI worked. No fetch was refused. pFUnit was not
fetched (tests only).

## 2. The brief's facts, checked

| Brief (section 5) | Found |
|---|---|
| Head `9c4b4ca`, CHANGELOG 1.2.0, latest tag `v2026-06-30` | True. But the tag commit `ecc0328` is **not an ancestor** of `9c4b4ca`. Both start from `5c11eaf`. The tag commit only changes the version date in `version.f90`. `9c4b4ca` also says `1.2.0-release` (dated 02-Jun-2026). Its 29 commits are listed in 10.1. |
| Fixed-step Gauss-Jackson calls `stop` | True (`numint.f90:534`). |
| Covariance with the STM, RK4 by default | True. `P(t) = Φ P₀ Φᵀ` with the cumulative Φ (`neptune.f90`, `propagate_set`). Taylor, RK4 and RK8 exist. |
| Fortran API on `Neptune_class` | True. The names are `init_neptune` and `propagate` (module `libneptune`), and `setNeptuneVar`, `getNeptuneData`, `getNeptuneCovarianceData` on the class. |
| OPI plugin is the only C interface | True. It is an OPI population plugin, built on OPI's C++ host library. |
| Units km, km/s, km² | Partly. State in km and km/s. The cross-section **input** is m², NEPTUNE converts it to km² (`satellite.f90:281`). |
| Covariance output inertial and UVW | True. UVW is radial, along-track, cross-track. |
| Third bodies Sun and Moon only | True for the force model. Planet names exist in the code, but no planet acceleration and no planet table. |
| `stop` in `numint.f90`, `hwm07.f90` | True, plus `version.f90:424`, `nrlmsise00.f:1246` and libslam `slam_error_handling.f90:1402` (section 4.3). |
| Log files and stdout | True. Also: the class constructor reads `data/eop19620101.txt` relative to the current folder (section 4.3). |
| Build: gfortran 8, CMake 3.12 | The CMake file asks for **3.21**. |
| `work/data` about 104 MB | 99 MB. It holds three full JPL SPICE kernels (60 MB) that the Chebyshev tables made unnecessary. |
| Data coverage | The bundled EOP file ends 2025-08-30, the ESA activity files 2025-03-29. The precession-nutation table covers 1975 to 2050, the Sun and Moon tables 1961 to 2053. |

The brief's open questions:

| Question | Answer |
|---|---|
| Licences | Section 10.4. Two blockers and many items that cannot be decided from here. |
| Windows build | It cross-compiles with mingw-w64 (Linux host). Not run on Windows (section 10.3). |
| GUI thread or child process | A `QThread` in the GUI process (`gui/run_worker.py:93`). Monte Carlo runs in a spawned child process (`gui/monte_carlo_process.py:257`). |
| Input covariance frame and units | `propagate` accepts GCRF only, in km and km/s (`neptune.f90`, `E_UNSUPPORTED_FRAME`). The input file reader can also convert UVW. SMS converts before the call. |
| Several calls without a reset | Not supported as such. Section 4.5 has the measured behaviour and the chosen split. |
| `ccsds_odm.py` and covariance | It reads and validates OEM covariance blocks and knows RSW, RTN and TNW. No writer emits one today (`write_opm`, `write_oem` have no covariance parameter). |

## 3. Architecture

### 3.1 Where NEPTUNE enters

NEPTUNE sits **beside** `SimulationService`, not inside it. The
Basilisk path keeps its code unchanged.

| Part | Place | Contents |
|---|---|---|
| Native source | `SpaceMissionStudio/native/neptune/` | `build.py` (fetch by pinned commit, build with CMake), `pins.json`, `CMakeLists.txt` of SMS, `sms_neptune_c.f90` (the wrapper). No compiled file is committed (OD-1). |
| Compiled files in the package | `spacemissionstudio/_neptune/` (made by CI, not in git) | `lib/` (wrapper, `libneptune`, `libslam-Fortran`; the Fortran runtime is vendored, 10.6) and `data/` |
| Binding | `spacemissionstudio/engine/neptune/binding.py` | `ctypes` calls to the wrapper. No Basilisk, no Qt. Runs only inside the worker. |
| Worker | `spacemissionstudio/engine/neptune/worker.py` | The process entry point and the message protocol (section 4.2) |
| Mapping | `spacemissionstudio/engine/neptune/mapping.py` | Scenario fields to NEPTUNE keys, units, frames, time (section 5) |
| Service | `spacemissionstudio/engine/neptune/service.py` | `NeptuneService` with the same `run()` and `run_live(on_progress, live_step_s, should_cancel)` as `SimulationService`, and the same `SimulationCancelled(partial_result)` |
| Availability | `spacemissionstudio/engine/neptune/availability.py` | Finds the library and data, gives a reason when absent |
| Covariance | `spacemissionstudio/engine/covariance.py` | Input checks, frame conversion, σ series. Basilisk-free. |
| Cross-check | `spacemissionstudio/engine/cross_check.py` | Builds on `run_comparison.py` (section 9) |
| Dispatch | `spacemissionstudio/engine/runner.py` (new) | `service_for(scenario)` returns `SimulationService` or `NeptuneService` |

The four callers of `SimulationService` change one line each to call
`service_for(...)`: `gui/run_worker.py:180`, `cli.py:304`, `api.py:118`
and `engine/mission_engine.py:232`. `long_run.py` stays Basilisk only.
A scenario with `propagator: "basilisk"` takes exactly the code path of
today.

### 3.2 The run flow

1. `Scenario.validate()` accepts the scenario (section 7.3).
2. `NeptuneService` converts each spacecraft's initial orbit with the
   existing `_orbit_ic_to_rv` code. This moves into a Basilisk-free
   helper, so both services call the same function.
3. It builds the output epoch grid: the TDB seconds that Basilisk would
   record, converted to UTC with `time_system.elapsed_to_utc` (section
   5.2).
4. It starts one worker process per spacecraft (in sequence by
   default), sends the settings, and reads progress and results.
5. It builds a `ResultSet` with the series names of a Basilisk run,
   where a series exists (section 6). Its `RunProvenance` names the
   propagator.

### 3.3 What stays cheap to add later (brief section 11)

| Out of scope item | Cost later | Why |
|---|---|---|
| Moon-centred propagation | Medium | The tag already has MCRF input and output types 6 and 7 at head (not at the tag). It needs a newer pin and a central-body mapping. |
| NEPTUNE as a planner geometry source | Low | The planner reads position series. A NEPTUNE run gives the same series. |
| Manoeuvres with NEPTUNE | Medium | NEPTUNE reads manoeuvres from a file (`neptune.mnv`). SMS can write that file into the worker's temporary folder. |
| Hybrid mode | High | Basilisk would need to take a trajectory as input. No change to this design blocks it. |

## 4. The binding and crash safety

### 4.1 OPI plugin or a thin wrapper

| Criterion | OPI plugin | Thin wrapper in SMS (recommended) |
|---|---|---|
| Extra dependency | OPI host library (C++, tag `OPI-2015` of 2018, LGPL-3.0 at that commit) and its plugin loader | None. libslam and NEPTUNE only. |
| Covariance | Yes, through `OPI_Covariance` | Yes, full 6 × 6 (GCRF) |
| Ephemeris table | No. One target epoch per call. | Yes, `getNeptuneData` and `getNeptuneCovarianceData` |
| Settings | A fixed set of properties | Every `setNeptuneVar` key, also the gravity coefficients |
| Error reporting | OPI error codes | NEPTUNE's code and message (`getLatestError`, `getNeptuneErrorMessage`) |
| Module state | `save` variables in the plugin as well | The library's own state only |
| Build effort | Build OPI, the plugin and NEPTUNE with OPI on | One extra Fortran file, about 200 lines in the prototype |
| Measured | Not built | Built and used for every number in this plan |

**Recommendation: the thin wrapper.** It needs no extra dependency,
reaches the ephemeris table and every setting, and is small. The OPI
plugin also calls `init_neptune` before every `propagate`, as the
wrapper must (section 4.5). So OPI brings no advantage.

The prototype wrapper exports these functions:

| Function | What it does |
|---|---|
| `smsn_create` | Makes the instance; sets the log file |
| `smsn_set` | Sets any key to a value given as text |
| `smsn_set_coeff` | Sets one gravity coefficient |
| `smsn_set_initial` | Sets the epochs, the state and the covariance |
| `smsn_init` | Calls `init_neptune` |
| `smsn_step` | Propagates to an epoch |
| `smsn_n_stored`, `smsn_get_stored` | Read the stored table |
| `smsn_error` | Gives the latest error code and message |
 The
production wrapper keeps this shape and adds the coverage queries of
section 5.8.

### 4.2 Crash safety: the worker process

**The measurement.** The prototype selected the Gauss-Jackson
integrator, which reaches `stop` in `numint.f90:534`. In a spawned worker
process the result was: the parent process kept running, the worker
ended with **exit code 0**, and no result arrived. A `stop` looks like
success to anyone who reads only the exit code.

In the GUI process the same `stop` closes SpaceMissionStudio at once,
with unsaved work lost.
A crash (a segmentation fault) or a hang has the same effect or worse.
These cannot be caught inside the process.

**The design.**

1. The library is loaded only in a worker process made with
   `multiprocessing.get_context("spawn")`, as the Monte Carlo batch does
   (`gui/monte_carlo_process.py`). The GUI process, the CLI process and
   the API caller never load it.
2. The worker changes to its own SMS temporary folder
   (`temp_folders.py` gets a new kind, `neptune`) before it loads the
   library. NEPTUNE's log, progress and output files can then only land
   there. The folder is removed after the run, also after a crash
   (`remove_left_behind` covers the kind).
3. Before the library loads, the worker sends its standard output and
   error to a log file (`os.dup2`).
   Fortran output then never reaches the user's console. The log goes
   into the run's log on error.
4. The parent and the worker talk through a `multiprocessing` pipe with
   typed messages: `progress`, `result`, `error`. **The parent treats
   every end without a `result` or `error` message as a failure**,
   whatever the exit code. It reports the last 20 lines of the worker
   log.
5. A watchdog in the parent ends a silent worker. The time limit is a
   parameter in `config/` (default 60 s). Cancel ends the
   worker the same way. On Windows the worker is in a Job Object with
   kill-on-close, as in `gui/monte_carlo_process.py:125`.
6. A result is written only after the full `result` message arrived.
   A partial result after cancel holds only the points that arrived.

The CLI and the API use the same worker. This also keeps NEPTUNE's
module state out of a long-lived Python session.

### 4.3 Hazards of the library and their treatment

| Hazard | Where | Treatment |
|---|---|---|
| `stop` with the Gauss-Jackson integrator | `numint.f90:534` | SMS never sets `PAR_INT_METHOD` 2. The worker contains any other `stop`. |
| `stop` with the integration log on | `numint.f90:2667` | SMS keeps `OPT_INT_LOGFILE` off. |
| `stop` in HWM07 (wind) | `hwm07.f90:2052`, `:2959` | Contained by the worker. Reported as "NEPTUNE stopped in the horizontal wind model". |
| `stop` on a logo read error | `version.f90:424` | SMS never prints the logo. |
| `STOP` on a wrong MSIS parameter set | `nrlmsise00.f:1246` | Internal check; contained by the worker. |
| `stop -1` on a fatal error with "abort" | `slam_error_handling.f90:1402` | The wrapper sets `errAction = 'RETURN'`. |
| The constructor reads `data/eop19620101.txt` relative to the current folder | `Neptune_class()` | The worker's temporary folder gets a link `data` to the data folder (a directory junction on Windows), or the worker starts in the data folder's parent and changes folder after the constructor. M1 picks one and tests both platforms. |
| Every `propagate` sets "not initialised" | `propagate_set` calls `setNeptuneVar(C_PAR_EARTH_RADIUS, ...)`, which clears the flag (`neptuneClass.f90:1388`) | The wrapper calls `init_neptune` again before the next call. The data files stay loaded, so this costs little (section 11.6). |
| Astronomical constants are set once per process | `init_neptune`: `if (.not. isAstroInitialized()) call initAstroConstants(...)` | A second run in the same process with another gravity model would keep the first model's radius. One run per worker process. |
| Too tight a tolerance gives a false "re-entered" | Measured: error 1206 at 1 × 10⁻¹³ (two cases) and at 1 × 10⁻¹² (one 14-day case) at 770 km altitude | SMS limits the tolerances (section 5.9). SMS checks the altitude of the last state before it reports a re-entry. Above the re-entry altitude it reports an integration failure. |
| The shadow-boundary correction doubles the epoch in-process | Measured: "Insufficient data … mjd 115178.1" = 2 × the start MJD, with `OPT_SRP_CORRECT` on. The executable path does not fail. | The option stays off until M1 finds the cause in the call order. |
| The bundled EOP and activity data end in 2025 | `work/data` | SMS gives NEPTUNE its own data (section 5.8). |

### 4.4 Concurrency

- **One NEPTUNE instance per process.** The library keeps module
  state: the error handler, the astronomical constants, the Sun and Moon
  tables, the wrapper's instance. Threads cannot share it.
- **One run per worker process.** A fresh process per run makes the
  constants of section 4.3 safe.
- **Several spacecraft:** one worker each, in sequence by default. A
  parameter allows parallel workers (default 1, maximum the CPU count).
- **Parallel tests (pytest-xdist):** each test starts its own worker, so
  tests do not share library state. Fixtures use their own temporary
  folders.
- **Monte Carlo:** refused for NEPTUNE in the first version (Q9). A
  NEPTUNE batch is cheap to add later: 400 propagations of 6 h took
  0.9 s in one process with the same settings.

### 4.5 Progress and cancel: how a run is split

The brief asked whether several consecutive calls without a reset give
the result of one call. The measurements (two-body, 1 day, 60 s output):

| Way to split | Result |
|---|---|
| One call, all points from the stored table | Reference |
| One call per output step, `init_neptune` again, no reset | State within 7 mm of the reference after 1 day. **The covariance breaks**: σ grows by 10¹⁰. |
| One call per 1 h chunk, no reset, points from the table | End states correct. **The stored points after the first chunk are wrong** (point 63 is near the initial position). |
| One call per chunk, restart (reset) from the last state and covariance | State within 0.15 m after 1 day at tolerance 1 × 10⁻¹⁰, within 4.7 cm after 6 h at 1 × 10⁻¹². σ within 5.4 × 10⁻⁷ (relative) of one call. |

**Chosen split:** chunks with a restart. Each chunk calls `init_neptune`
and `propagate` with reset from the last state and covariance. The
points inside a chunk come from NEPTUNE's table. The default chunk is
1/60 of the span, at least 1 h, which gives about 60 progress steps,
like `run_live` today. Cancel ends the worker between two chunks.

**The effect is measured, not zero.** Each restart starts the
Störmer-Cowell integrator again. The run summary and the models page
state the effect. A parameter `neptune.progress_chunks` (default 60)
allows one chunk (no progress, exact one-call result) for a reference
run. M2 measures the effect for every NEPTUNE template and writes the
values into the models page.

### 4.6 Errors

NEPTUNE's error code and message become an `SMS` error with the field
to change, for example:

- 1206, re-entry, with the last altitude below the re-entry altitude:
  the run ends cleanly with the finding `run.reentry_stopped`, as today.
- 1206 with the altitude above it: "NEPTUNE integration failed at
  2025-01-17T13:42:51Z (the integrator lost the step). Relax
  `neptune.integrator.relative_tolerance`."
- 509, input file not found: "NEPTUNE data file `<name>` is missing.
  Repair the installation (Settings › Reference data)."
- No `result` message: "NEPTUNE stopped without a result (worker exit
  code 0). The last lines of its log: …"

M1 makes a table of all error codes in `neptuneErrorHandling.f90` and
`slam_error_handling.f90` with their SMS messages.

### 4.7 Availability

`availability.py` looks for the wrapper library, `libneptune`,
`libslam-Fortran` and the data folder. It looks in this order:

1. the folder in the environment variable `SMS_NEPTUNE_HOME`;
2. the package's own folder `spacemissionstudio/_neptune/` (every wheel
   and both installers, OD-1);
3. the folder that `native/neptune/build.py` fills in a source checkout.

It loads the library in a short-lived worker and asks its version. When
a part is missing, the propagator choice is disabled. The reason shows
next to it, with a link to the build instructions
(`docs/developer/neptune-build.md`, M1). An install from the sdist, and a
platform without a wheel, have no library. NEPTUNE shows as unavailable
there.

## 5. Mapping of settings and conventions

### 5.1 The table

| Quantity | SMS field | NEPTUNE key | Conversion | Test |
|---|---|---|---|---|
| Initial position | `spacecraft[i].orbit` through `_orbit_ic_to_rv` (EME2000, m) | `INITIAL_STATE` `%r` (GCRF, km) | ÷ 1000; frame identity (5.3) | Identity of the handed-over state, bit for bit |
| Initial velocity | as above (m/s) | `INITIAL_STATE` `%v` (km/s) | ÷ 1000 | as above |
| Epoch | `epoch_utc` (ISO, UTC) | `EPOCH_START_GD`, state epoch (UTC MJD) | ERFA UTC to MJD | Round trip to 1 µs |
| End of run | `sim_settings.duration_days` (TDB) | `EPOCH_END_GD` (UTC) | `elapsed_to_utc` | Same last epoch as Basilisk |
| Output epochs | `record_interval_s` (0 = each step) | `OUTPUT_STEP`, `OPT_STORE_DATA` (s) | The TDB grid of Basilisk, converted to UTC (5.2) | Epochs agree to 1 × 10⁻¹¹ d (measured) |
| Integrator | `sim_settings.integrator` | `PAR_INT_METHOD` = 1 always | Not applicable; shown as "not used by NEPTUNE" | Refusal test for nothing; GUI test for the label |
| Dynamics step | `sim_settings.dynamics_task_rate_s` | none (variable step) | Not applicable; it sets the output step when `record_interval_s` is 0 | Series length equals Basilisk's |
| Tolerances | `neptune.integrator.relative_tolerance`, `absolute_tolerance` | `PAR_INT_RELEPS`, `PAR_INT_ABSEPS` | absolute in km | Two-body test (11.2) |
| Gravity degree | `gravity.central_body_degree` | `GEOPOTENTIAL` | equal, 0 to 85 | Refusal above 85 |
| Gravity field | `neptune.gravity_model` | `OPT_GEO_MODEL` and `HARMONIC_C`/`HARMONIC_S` | `ggm03s`: EGM2008 loaded, then each GGM03S coefficient set de-normalised (5.4) | J2 and degree-20 tests (11.3) |
| Earth μ, radius | fixed in each tool | fixed in NEPTUNE | none possible (5.4) | Two-body against Kepler with each μ |
| Atmosphere | `space_weather.atmosphere_model` | `ATMOSPHERE`, `OPT_ATMOSPHERE_MODEL` | `nrlmsise00` → 2, `exponential` → 1, `tabular` → refused; JB2008 → 3 only in the NEPTUNE block | Drag test (11.4) |
| Space weather | `space_weather.*` resolved file | `FILE_SOLMAG` | the same CelesTrak CSSI file (5.6) | Same file hash in both provenances |
| Long-term activity | the MSFC prediction and the mean Ap of SMS | `OPT_SOL_FORECAST`, `OPT_AP_FORECAST` | SMS writes its resolved values into the file it gives NEPTUNE, so the forecast values are not used | Coverage check (5.8) |
| Drag on | `spacecraft[i].enable_drag` | `ATMOSPHERE` | ON/OFF | |
| Drag coefficient | `drag_coeff` | `PAR_CDRAG` | equal; same definition `a = −½ ρ C_D A/m |v_rel| v_rel` | Drag test |
| Drag area | `drag_area_m2` | `PAR_CROSS_SECTION` (m² input) | equal. One area for drag and SRP in NEPTUNE (5.7). | Refusal when `drag_area_m2` ≠ `srp_area_m2` with both on (Q11) |
| Mass | `dry_mass_kg` + propellant (`solar_arrays.hub_mass_kg`) | `PAR_MASS` (kg) | equal | |
| SRP on | `enable_srp` | `SRP` | ON/OFF | |
| SRP coefficient | `srp_coeff` (Basilisk Cr = 1 + ρ) | `PAR_CREFL` | equal; NEPTUNE stores `reflSpec = Cr − 1` and uses `1 + reflSpec` (`neptune.f90:212`, `radiation.f90:1487`) | Periodic SRP amplitude agrees to 0.14 % radial (11.4) |
| Shadow | `dynamics.shadowing_bodies` (Basilisk `eclipse`) | `OPT_SHADOW` = `CONICAL`; `OPT_SRP_CORRECT` | NEPTUNE has the Earth only | Shadow comparison in M2 |
| Third bodies | `gravity.third_body_perturbers` ⊆ {sun, moon} | `SUN`, `MOON` | ON/OFF; others refused | Sun and Moon effect agrees to 0.3 mm (11.3) |
| Albedo | `gravity.albedo` | `ALBEDO` | ON/OFF; NEPTUNE's model differs from Basilisk's | Listed in the cross-check report |
| Re-entry altitude | `dynamics.reentry_altitude_km` (config, 100 km) | `PAR_REENTRY` (km) | equal | Re-entry test |
| Wind, tides | none | `HORIZONTAL_WIND`, `SOLID_TIDES`, `OCEAN_TIDES` | NEPTUNE block, off by default | |
| Earth orientation | NAIF PCK `earth_*_combined.bpc` | `FILE_EOP` (CelesTrak `EOP-All.txt` format) | new reference data (5.8) | Degree-20 cross-track 2 mm (11.3) |

### 5.2 Time

- **SMS:** the epoch is UTC. Simulation time is TDB seconds since the
  epoch. SPICE does UTC to TDB with `naif0012.tls`.
- **NEPTUNE:** every epoch is a UTC MJD. It adds ΔAT (its own leap
  second table in libslam, `delta_AT`) and 32.184 s for TT. The Sun and
  Moon tables are indexed by the UTC MJD and hold the positions at TT.
  The prototype confirmed this: the Sun and Moon effect agrees with
  Basilisk to 0.3 mm in 1 day. `getBodyPosition` computes `TT_j2000`
  and does not use it; this is a leftover, not an error.
- **The output grid.** SMS keeps Basilisk's TDB grid. It converts each
  TDB time to UTC with `elapsed_to_utc` and asks NEPTUNE for those UTC
  epochs. The series then have the same `time_s` as a Basilisk run.
  TDB − UTC changes by 2.8 × 10⁻⁵ s in 1 day; ignoring it would move a
  LEO position by 0.2 m.
- **Resolution.** An epoch passes as a double-precision MJD. Its step
  at MJD 60 000 is 0.6 µs, which is 5 mm along a LEO orbit. M1 checks
  whether the Gregorian epoch string of NEPTUNE gives a finer
  resolution.
- **Leap seconds.** Both sides have the leap second of 2017 and no later
  one (none was announced). M6 adds a test that both tables agree for
  every date in the coverage.

### 5.3 Frames: the decision on the frame bias

SMS's inertial frame is SPICE `J2000`. NAIF treats J2000 and ICRF as
the same frame (`engine/tle.py:40-45`). NEPTUNE integrates in GCRF. The
frame bias between EME2000 and GCRF is 23.0 mas, a 0.74 m shift of a
LEO position.

The prototype ran both ways at degree 2 with the same field:

| Hand-over | Cross-track difference after 1 day |
|---|---|
| Rotate by the frame bias (EME2000 → GCRF, and back) | 0.045 m |
| Identity (EME2000 taken as GCRF) | 0.000 m |

The identity agrees better because Basilisk's Earth-fixed frame comes
from NAIF's ITRF93 kernel, which is referenced to J2000 as if it were
ICRF. **Decision proposed (Q5): the identity.** SMS hands over its
EME2000 state as GCRF and reads NEPTUNE's GCRF state back as EME2000.
This matches what SMS already does for TLEs. The models page states the
23 mas and its 0.74 m size.

### 5.4 Gravity

| | SMS (Basilisk) | NEPTUNE |
|---|---|---|
| Field | GGM03S, degree up to 180 | EGM96, EGM2008, EIGEN-GL04C, degree up to 85 |
| μ | 398 600.436 km³/s² (`gravBodyFactory`) | 398 600.4415 km³/s², fixed for every field (`slam_astro.f90`) |
| Radius | 6 378 136.6 m; GGM03S coefficients rescaled from 6 378 136.3 m so that C·R² stays the same | 6 378 136.3 m (EGM96, EGM2008), 6 378 136.46 m (EIGEN-GL04C) |
| C20 | −4.841 692 638 × 10⁻⁴ (GGM03S, tide-free) | −4.841 651 438 × 10⁻⁴ (EGM2008, tide-free) |
| Time-variable terms | none | `dCdt` for degrees 2 to 4, where the file has them |

- **The μ difference cannot be removed.** NEPTUNE has no key for μ.
  Δμ/μ = 1.4 × 10⁻⁸ gives about 18 m along-track per day in LEO from the
  same state (analytical: 17.96 m; measured: 17.77 m). The cross-check
  report states it with its analytical size.
- **GGM03S in NEPTUNE.** `setNeptuneVar("HARMONIC_C", n, m, value)`
  overwrites a loaded coefficient, de-normalised. The prototype loaded
  EGM2008 to the scenario degree and set each GGM03S coefficient. At
  degree 2 the cross-track difference fell from 3.8 m to 0.045 m, at
  degree 20 to 2 mm. **Proposed (Q7):** a NEPTUNE gravity model
  `ggm03s` (the default), which SMS builds from the same file Basilisk
  reads. EGM96, EGM2008 and EIGEN-GL04C stay selectable.
- **Open in M2:** the `dCdt` terms of the base field may remain active
  when SMS overwrites the coefficients. Over 1 day they had no visible
  effect (the 2 mm cross-track). M2 checks a 30-day case.

### 5.5 Drag

Both sides use NRLMSISE-00 and `a = −½ ρ C_D (A/m) |v_rel| v_rel`, with
the atmosphere turning with the Earth. Known differences: SMS takes
the density at the WGS-84 geodetic altitude (`geodetic_atmosphere`);
NEPTUNE has its own Fortran port of NRLMSISE-00 (`nrlmsise00.f`,
`nrlmsise00Class.f90`). The F10.7 and Ap inputs come from the same file,
but each tool picks the daily, 81-day and 3-hour values itself. Section
11.4 has the measured 1.7 %.

### 5.6 Space weather

NEPTUNE detects the file format from its content (`atmosphere.f90:82`,
the key `CssiS`). SMS's bundled `data/spaceweather/SW-All.txt` and its
fetched `SW-All.csv` (after conversion back to the CSSI text form) are
that format. The prototype gave NEPTUNE SMS's bundled file through
`FILE_SOLMAG`. **Both tools then read the same file**, which goes into
both provenance records with its SHA-256.

Beyond the observed record, SMS writes its resolved MSFC prediction into
the file for NEPTUNE. Both tools then use the same forecast. JB2008 needs
other indices (`SOLFSMY.TXT`, `DTCFILE.TXT` from Space Environment
Technologies); their licence is open (section 10.4).

### 5.7 Radiation pressure and shadow

- Coefficient: the same definition (table 5.1). The measured periodic
  SRP amplitudes agree to 0.14 % (radial) and 0.4 % (cross-track).
- Area: NEPTUNE has one cross-section for drag and SRP in its cannonball
  model. SMS has two fields. When they differ and both forces are on,
  NEPTUNE cannot model the scenario: SMS refuses with a message (Q11).
- Shadow: NEPTUNE uses a conical model of the Earth only. Basilisk's
  `eclipse` module can take more bodies (`dynamics.shadowing_bodies`).
  With `tracked_bodies`, NEPTUNE is refused.

### 5.8 Data that NEPTUNE reads and its coverage check

| Data | Source for NEPTUNE in SMS | Coverage |
|---|---|---|
| Space weather | The SMS-resolved CSSI file (5.6), written into the worker folder | From SMS's own resolution |
| Earth orientation | New SMS reference data: CelesTrak `EOP-All.txt` (same host as space weather, `celestrak.org`), fetched with consent, bundled at build time | Observed and predicted span of the file |
| Precession-nutation table | `txys_interpolation.dat` (bundled) | MJD 42 413 to 70 171 (1975 to 2050) |
| Sun and Moon | `DE-430_Earth_J2000_SUN.dat`, `…_MOON.dat` (bundled) | 1961-01-01 to 2053-10-08 |
| Gravity fields | `egm2008.dat`, `egm96.dat`, `eigen_gl04c.dat` (bundled); GGM03S from Basilisk's support data | none |

Before a run, `NeptuneService` checks every row against the run's span
and refuses with the field and the date ("NEPTUNE's precession-nutation
table ends 2050-12-31; set `sim_settings.duration_days` to at most …").
The wrapper adds small queries for the first and last date of each
loaded table, so the check reads NEPTUNE's own limits.

### 5.9 The NEPTUNE block

Defaults give the closest match to the Basilisk run (extras off).

| Field | Unit | Default | Allowed | NEPTUNE key |
|---|---|---|---|---|
| `gravity_model` | - | `ggm03s` | `ggm03s`, `egm2008`, `egm96`, `eigen_gl04c` | `OPT_GEO_MODEL`, coefficients |
| `atmosphere_model` | - | `same` (the scenario's) | `same`, `nrlmsise00`, `jb2008`, `exponential` | `OPT_ATMOSPHERE_MODEL` |
| `horizontal_wind` | - | false | | `HORIZONTAL_WIND` |
| `solid_tides` | - | false | | `SOLID_TIDES` |
| `ocean_tides` | - | false | | `OCEAN_TIDES` |
| `albedo` | - | from `gravity.albedo` | | `ALBEDO` |
| `integrator.relative_tolerance` | - | 1 × 10⁻¹¹ | 1 × 10⁻¹² to 1 × 10⁻⁸ | `PAR_INT_RELEPS` |
| `integrator.absolute_tolerance` | km | 1 × 10⁻¹² | 1 × 10⁻¹³ to 1 × 10⁻⁹ | `PAR_INT_ABSEPS` |
| `shadow_boundary_correction` | - | false | (true after M1 fixes 4.3) | `OPT_SRP_CORRECT` |
| `reentry_altitude_km` | km | from `dynamics.reentry_altitude_km` | 0 to 1000 | `PAR_REENTRY` |
| `progress_chunks` | - | 60 | 1 to 1000 | (SMS) |
| `covariance` | | section 8 | | |

The tolerance default is 1 × 10⁻¹¹ / 1 × 10⁻¹², not the tighter values
of the prototype, because 1 × 10⁻¹² failed in one 14-day case
(section 4.3). M2 measures the error and the failures over all NEPTUNE
templates and can change the default with the numbers.

## 6. Result series of a NEPTUNE run

`<sc>` is the spacecraft name, `<gs>` a ground station. "Post" means
existing SMS code that needs no running Basilisk simulation. The owner
decides this list at the gate (Q10).

| Series (Basilisk `orbit_only`) | Source in Basilisk | NEPTUNE run |
|---|---|---|
| `<sc>.position_N`, `<sc>.velocity_N` | recorder | **NEPTUNE**, km → m, GCRF taken as EME2000 |
| `<sc>.orbit_elements.*` (6 series) | post, `_osculating_elements` (`orbitalMotion.rv2elem`) | **Post**, the same code, with SMS's μ |
| `<sc>.orbit_elements_mean.*` | post, `_mean_elements` (`cl_mean_osc_map`) | **Post**, the same code. Its J2 and radius are Basilisk's; the run summary says so. |
| Altitude (re-entry check) | post | **Post**, the same code |
| Ground track (GUI and 3D view) | post, `scene3d.ground_track_deg` | **Post**, the same code |
| `<sc>.eclipse.illumination_factor` | recorder on Basilisk's `eclipse` | **Absent** in the first version, or option (b) or (c) of Q10 |
| `<gs>.access_to_<sc>.*` | recorder on `groundLocation` | **Absent**, or option (b) or (c) of Q10 |
| `<gs>.access_to_<sc>.link_margin_db` | post from the access series | Follows the access series |
| Station keeping, constant thrust, phasing, ROE formation, navigation | Python modules in the Basilisk task | **Refused** (section 7.3) |
| `<sc>.data_handling.*` | recorder and ledger | **Refused** in the first version (it needs the access series) |
| `ephemeris.<body>.*` | recorder on SPICE | **Absent**; the thermal and operations features that need it are refused with NEPTUNE |
| Conservation warnings | post (`conservation_drift_warnings`) | **Post** for a two-body NEPTUNE run |
| New: `<sc>.covariance.*` | none | **NEPTUNE** (section 8) |

**Q10 options for eclipse and access:** (a) absent, named in the run
summary; (b) new Basilisk-free code (conical shadow and station
geometry with SPICE), verified against Basilisk; (c) a short Basilisk
"replay" that feeds the NEPTUNE trajectory to Basilisk's own `eclipse`
and `groundLocation` modules, so both runs use one definition.
**Recommendation: (a) in the first version, (c) as a follow-up.** (c)
reuses the verified models but runs Basilisk modules, which the brief's
wording ("does not need a running Basilisk simulation") excludes
without the owner's consent.

## 7. Schema changes and migration

### 7.1 New fields (schema version 10)

| Field | Type | Default | Where |
|---|---|---|---|
| `sim_settings.propagator` | `"basilisk"` \| `"neptune"` | `"basilisk"` | `SimSettings` |
| `neptune` | `NeptuneConfig` or null | null (all defaults) | `Scenario`, like `operations` |
| `spacecraft[i].initial_covariance` | `CovarianceConfig` or null | null | `SpacecraftConfig` |

The names follow the schema. They are snake_case, with the unit in
the name (`_km`, `_m`, `_s`). A feature section is a top-level block. The field comments feed `field_help.json` through
`scripts/build_field_help.py`.

### 7.2 Examples

A NEPTUNE run with the closest match to Basilisk:

```json
{
  "simulation_mode": "orbit_only",
  "sim_settings": {"propagator": "neptune", "duration_days": 7.0, "record_interval_s": 60.0},
  "neptune": {"gravity_model": "ggm03s"}
}
```

A NEPTUNE run with its extra models and a covariance:

```json
{
  "simulation_mode": "orbit_only",
  "sim_settings": {"propagator": "neptune", "duration_days": 3.0},
  "neptune": {
    "gravity_model": "egm2008",
    "atmosphere_model": "nrlmsise00",
    "solid_tides": true,
    "ocean_tides": true,
    "integrator": {"relative_tolerance": 1e-11, "absolute_tolerance": 1e-12},
    "covariance": {"method": "rk4", "step_s": 60.0, "gravity_degree": 2,
                   "drag_partials": true, "sun_partials": false,
                   "moon_partials": false, "srp_partials": false}
  },
  "spacecraft": [{
    "name": "sat-1",
    "initial_covariance": {
      "frame": "rsw",
      "form": "sigmas",
      "position_sigma_m": [100.0, 300.0, 50.0],
      "velocity_sigma_m_s": [0.3, 0.1, 0.05]
    }
  }]
}
```

A full matrix uses `"form": "matrix"` and `"matrix"` (6 × 6 rows, m and
m/s: m², m²/s, m²/s²), with `"frame": "eme2000"` or `"rsw"`.

### 7.3 Refusals

Each refusal is in `Scenario.validate()` and again in the engine, with a
rule in `findings.RULES` and a test. The message names the field and the
fix, like the existing rules. Examples:

| Case | Message (draft) |
|---|---|
| `simulation_mode: full_attitude` | `sim_settings.propagator "neptune" needs simulation_mode "orbit_only" -- NEPTUNE propagates the orbit only. Set simulation_mode to "orbit_only" or the propagator to "basilisk".` |
| Mission sequence | `mission_sequence has N commands, but NEPTUNE runs have no manoeuvres. Remove the commands or set sim_settings.propagator to "basilisk".` |
| Station keeping, GEO station keeping, phasing, constant thrust | `sat-1: station_keeping is set, but NEPTUNE runs have no orbit control. ...` |
| ROE formation | as above, with `roe_formation` |
| Optical or landmark navigation, data handling, operations, thermal | as above, with the field |
| Central body not Earth | `gravity.central_body "mars barycenter": NEPTUNE propagates Earth orbits only. ...` |
| Polyhedral gravity | `gravity.polyhedral_gravity needs a small body; NEPTUNE ...` |
| Degree above 85 | `gravity.central_body_degree 120 is above NEPTUNE's limit of 85. Set it to 85 or less, or use the Basilisk propagator.` |
| Third bodies other than Sun and Moon | `gravity.third_body_perturbers has "jupiter"; NEPTUNE models the Sun and the Moon only. ...` |
| Shadowing bodies other than the Earth | `dynamics.shadowing_bodies "tracked_bodies": NEPTUNE shadows by the Earth only. ...` |
| Tabular atmosphere | `space_weather.atmosphere_model "tabular" has no NEPTUNE equivalent. ...` |
| Different drag and SRP areas, both on (Q11) | `sat-1: drag_area_m2 1.0 and srp_area_m2 2.5 differ; NEPTUNE has one area. ...` |
| Data coverage (5.8) | `the run ends 2051-02-01, after NEPTUNE's precession-nutation table (2050-12-31). ...` |
| Monte Carlo with NEPTUNE (Q9) | `monte_carlo is set; Monte Carlo batches use the Basilisk propagator only in this version.` |
| Covariance with the Basilisk propagator | `sat-1: initial_covariance needs sim_settings.propagator "neptune". ...` |
| Covariance degree above the state degree | `neptune.covariance.gravity_degree 8 is above gravity.central_body_degree 6. ...` |
| Library absent | `NEPTUNE is not available on this computer: <reason>. See docs/developer/neptune-build.md.` |

Fields that do not apply (`sim_settings.integrator`,
`dynamics_task_rate_s` as a step) stay in the file. The form shows them
as "Not used by NEPTUNE", and the run summary lists them.

### 7.4 Migration

`_migrate_9_to_10(data)` sets `data["sim_settings"]["propagator"] =
"basilisk"` when it is missing and sets `schema_version` to 10. The
`neptune` block and `initial_covariance` are additive and absent in old
files. Version 10 marks the files that 2.24.0 and earlier cannot read.
Every template keeps `"basilisk"`, so the golden files stay
byte-identical (they capture results, not the file).

## 8. Covariance

### 8.1 Input

- Per spacecraft, `initial_covariance` (7.2): a full 6 × 6 matrix or the
  six standard deviations, in `eme2000` or `rsw` (radial, along-track,
  cross-track), in m and m/s.
- Checks: symmetric to 1 × 10⁻¹² relative; positive semi-definite (the
  smallest eigenvalue ≥ −1 × 10⁻¹² × the largest); finite. A failed
  check is a refusal with the eigenvalue.
- SMS converts RSW to EME2000 with the initial state, then m to km. It
  passes the matrix as GCRF (5.3). This is the conversion NEPTUNE's own
  reader does (`rdinp.f90`: `C_eci = Jᵀ C_uvw J`).

### 8.2 Settings (`neptune.covariance`)

| Field | Unit | Default | NEPTUNE key |
|---|---|---|---|
| `method` | - | `rk4` (`taylor`, `rk4`, `rk8`) | `PAR_INT_COV_METHOD` |
| `step_s` | s | 60 (a divisor of the output step, ≤ it) | `PAR_INT_COV_STEP` |
| `gravity_degree` | - | 2 (≤ the state degree) | `COVARIANCE_GEOPOTENTIAL` |
| `drag_partials`, `sun_partials`, `moon_partials`, `srp_partials` | - | true when the force is on, else false | `COVARIANCE_DRAG`, `_SUN`, `_MOON`, `_SRP` |

NEPTUNE's "noise matrix" (`CORRELATION_MATRIX`) stays off in the first
version.

### 8.3 Output series

| Series | Columns | Unit |
|---|---|---|
| `<sc>.covariance.matrix_N` | the 21 upper-triangle elements | m², m²/s, m²/s² |
| `<sc>.covariance.matrix_RSW` | 21 elements in RSW | as above |
| `<sc>.covariance.position_sigma_RSW` | radial, along_track, cross_track | m |
| `<sc>.covariance.velocity_sigma_RSW` | radial, along_track, cross_track | m/s |
| `<sc>.covariance.position_sigma_N`, `velocity_sigma_N` | x, y, z | m, m/s |

The RSW frame comes from the NEPTUNE state at each point. The frame
conversion is a pure rotation, tested for a round trip exact to
rounding. A Basilisk run has no covariance series. Its run summary says
"No covariance: the Basilisk propagator does not propagate one".

### 8.4 Plots and exports

- Plots: the σ series in RSW, one plot for position and one for
  velocity, with units, from the existing plot catalogue.
- Exports: `ccsds_odm.write_oem` gets optional covariance blocks
  (`COVARIANCE_START` … `COVARIANCE_STOP`, `EPOCH`, `COV_REF_FRAME`
  EME2000 or RSW, km², km²/s, km²/s², lower triangle). `write_opm` gets
  the optional covariance block of the OPM. The existing reader
  validates each export in the tests (round trip).
- The covariance goes into the run bundle like any series.

### 8.5 Limits, stated in the models page

A linearised, Gaussian, 6 × 6 propagation of the state only. No
parameter uncertainty (C_D, area, density) and no process noise in the
first version. The STM uses its own gravity degree. It is valid while
the errors stay small enough for a linear model. The Monte Carlo check
of 11.5 gives one measured case.

## 9. Cross-check

- **Where:** CLI `spacemissionstudio cross-check scenario.json
  [--out FILE.json]`, API `api.cross_check(scenario) -> CrossCheck`, GUI
  **Results › Compare** with a source "Cross-check with NEPTUNE".
  Proposed as a run option, not a scenario field (Q13).
- **What runs:** first the Basilisk run as today. Then NEPTUNE runs
  from the same initial state, epochs and output grid, with the mapped
  settings. Its `neptune.gravity_model` is always `ggm03s`. Both runs keep their own
  provenance.
- **What it reports:** per spacecraft, time series of the position and
  velocity difference: magnitude and RSW components, with the largest
  and the final value. It builds on `run_comparison.compare` (scenario
  diff, figures) and adds a new `state_difference` part. The RSW frame
  is that of the Basilisk state.
- **The list of known modelling differences,** each with its size
  where the plan can give one:

| Difference | Expected size (LEO, 1 day) | Source |
|---|---|---|
| Earth μ | about 18 m along-track (analytical value printed per run) | 5.4 |
| Gravity field | none with `ggm03s`; metres with another field | 5.4 |
| Frame bias | none with the identity hand-over | 5.3 |
| Shadow model | the SRP residual (M2 measures it) | 5.7 |
| Atmosphere implementation and inputs | the drag difference (M2 measures it) | 5.5 |
| Integrator and tolerances | below 0.15 m | 11.2 |
| Albedo model | when on | 5.1 |

The report does not call either result an error. The text says "the
two propagators differ by …" and lists the differences.

## 10. Build, bundling and licences

### 10.1 Pins

| Component | Commit | Reason |
|---|---|---|
| Component | Source | Commit | Reason |
|---|---|---|---|
| NEPTUNE | `https://github.com/0h3xn4/neptune_forked` | `9c4b4cae0bc82c038c2a8a6c0259f3c2b8a760cc` | The owner's decision OD-3 |
| libslam | `https://github.com/Space-Systems/libslam` | `f3d0484bede85ec12457b457bc1c6dce4e3cef36` | The commit that `9c4b4ca` records |
| OPI | `https://github.com/Space-Systems/OPI` | `72f9a63bd89bb27ef75f3fc823341611c7d0a474` | Recorded, not fetched: not used (4.1) |
| pFUnit | `https://github.com/Goddard-Fortran-Ecosystem/pFUnit` | `26ac761630dd3012081d67ce03ee99bff2dbe8d9` | Recorded, not fetched: tests only |

`native/neptune/build.py` fetches each commit by its full SHA (`git
fetch --depth 1 origin <sha>`), checks the SHA, and builds. No git
submodule and no `.gitmodules` in the repository root. The fork's
`.gitmodules` still names the upstream libslam, OPI and pFUnit. The
build script does not use it; it reads `pins.json`.

**Recommendation (Q16): fork libslam too.** Then every source that SMS
compiles is under the owner's control. OPI and pFUnit are not compiled,
so they need no fork.

**The commits from the tag to `9c4b4ca`** (newest first). `ecc0328`
(the tag) is not in this line; it only changes the version date.

| Commit | Date | Subject | Matters for this design |
|---|---|---|---|
| `9c4b4ca` | 2026-07-01 | Merge pull request #59 (add-moon-reference-system) | The pinned commit |
| `11ad8d6` | 2026-07-01 | Merge branch 'master' into add-moon-reference-system | No |
| `a883063` | 2026-07-01 | Reflect the renaming of the function names (inertial to gcrf) | Names in libslam; the wrapper does not call them |
| `6baae7d` | 2026-07-01 | Automate setup of work directory for lro validation | No (validation) |
| `0ef8549` | 2026-06-30 | Initialize the lunar gravity model | Only with lunar harmonics (a Moon degree above 1); SMS keeps the Moon a point mass |
| `606182f` | 2026-06-30 | Merge pull request #60 (dla/align2) | No |
| `46fa311` | 2026-06-30 | Add lunar gravity potential unit test | No |
| `54ef293` | 2026-06-30 | Write lunar gravity acceleration to file when harmonics are used | **Yes:** a file write in the library. Only with lunar harmonics; the worker folder contains it. |
| `5fc1456` | 2026-06-30 | Disable distinct harmonics feature by default for lunar gravity | No |
| `c32fc84` | 2026-06-30 | Reduce the covariance dimension back to 6 | **Yes:** the covariance is 6 × 6, as the wrapper expects |
| `ab1a058` | 2026-06-26 | Updated libslam branch | **Yes:** the libslam pin `f3d0484` |
| `56afb21` | 2026-06-26 | Add gravity constant keyword support in model file headers | Checked: it adds a keyword for the lunar field; the Earth μ stays 398 600.4415 km³/s² |
| `538f942` | 2026-06-26 | Add missing moon harmonics file in data folder | `AIUB-GRL350A.gfc` (5.6 MB); not bundled |
| `b3eab5b` | 2026-06-26 | Remove pFunit test for Moon reductions | No |
| `22ad5f7` | 2026-06-26 | Always check the altitude above the Moon surface when Moon perturbations are on | A new refusal path; the error table of 4.6 gets it |
| `5236c42` | 2026-06-26 | Moving python deps into requirements.txt | No |
| `7a42f3e` | 2026-06-03 | Update README.md (propagation around Moon) | No |
| `2530112` | 2026-06-02 | Fix radiation ctest | No |
| `4b53970` | 2026-06-02 | Disable OPI in the GitHub workflow | No |
| `28b4211` | 2026-06-02 | Fix build issue in workflow on GitHub | No |
| `7a2b087` | 2026-06-02 | Refactor CMake workflow | Checked: the CMake build with OPI off works |
| `da6a321` | 2026-06-02 | Enable pFUnit support in CMake configuration | No (`ENABLE_PFUNIT=OFF`) |
| `af50e41` | 2026-06-02 | Update CMake workflow for the branch | No |
| `c8c106c` | 2026-06-02 | Update changelog and versioning for NEPTUNE 1.2.0 release | The version string |
| `31dd961` | 2026-06-02 | Fix issues when using the new lunar gravity perturbation | Only with lunar harmonics |
| `57f8594` | 2026-05-21 | Add MCRF validation script | No |
| `41db5c4` | 2026-05-21 | Add support for moon reference systems | **Yes:** input types 6 and 7 (Moon-centred). Out of scope; makes Moon-centred propagation cheaper later (3.3). |
| `f4a0f22` | 2026-05-21 | Add checkIn and checkOut for neptune-sa | No |
| `f4862f1` | 2026-05-21 | Reference libslam with moon reference systems | The libslam pin |

At `9c4b4ca` the input file of `neptune-sa` has a breaking change: the
Moon line encodes the lunar harmonic degree. The wrapper does not read
input files, so it is not affected. The fidelity test of M1 uses the
new input format.

### 10.2 Linux

- CMake 3.21 or newer, gfortran 8 or newer. Built in Phase 1 with gfortran 13.3.
- The SMS build has its own CMake file. It lists NEPTUNE's unmodified
  source files and leaves out `alt2gph.f90` (Q2) and the test programs.
- The `.so` files need `libgfortran.so.5` and `libquadmath.so.0`. The
  installer bundles both, next to the NEPTUNE libraries, with an
  `RPATH` of `$ORIGIN`.

### 10.3 Windows

- **Measured:** libslam, NEPTUNE (`libneptune.dll`, `neptune-sa.exe`)
  and the wrapper cross-compile on Linux with mingw-w64 gfortran 13.2,
  at the tag and at `9c4b4ca`.
  The DLLs need `libgfortran-5.dll`, `libquadmath-0.dll`,
  `libgcc_s_seh-1.dll` and `libwinpthread-1.dll`.
- **Not measured:** a run on Windows. This environment has no Windows
  and no Wine. So "the same results on Windows" is open.
- **Plan (M1):** build natively in MSYS2 MinGW64 on `windows-latest`
  with the `msys2/setup-msys2` action pinned by commit, as the brief
  names. Then run the wrapper-fidelity and two-body tests on Windows in
  the `platforms` job. The cross-compile stays as a fallback.

### 10.4 Licences

From the licence texts in the source, read in Phase 1:

| Item | Licence | Bundle? |
|---|---|---|
| NEPTUNE | Apache-2.0 (`LICENSE`) | Yes |
| libslam | Apache-2.0 (`LICENSE`) | Yes |
| SOFA-derived routines in libslam (`slam_iaupn.f`, `slam_iaupn76.f`) | SOFA licence: copy and distribute allowed; a derived work must not use the `iau` prefix and must say it is not SOFA | Yes, if the files are intact SOFA copies. M6 compares them with the SOFA releases. |
| `alt2gph.f90` (NRLMSIS 2.0) | NRL-SOF-014-1: "academic, non-commercial, purposes only", no modification, no dissemination for commercial use | **No.** Left out of the SMS build (Q2). |
| `msis20.parm` | the same NRL licence ("any supporting data") | **No** |
| OPI at `72f9a63` | LGPL-3.0 (MIT at OPI's current master) | Not used |
| libgfortran, libgcc_s | GPL-3.0-or-later with the GCC Runtime Library Exception 3.1 | Yes. Needs a new allowlist entry and its texts (Q4). |
| libquadmath | LGPL-2.0-or-later (`COPYING.LIB` is LGPL 2.1) plus Sun notices | Yes, dynamic linking. Ship the texts. |
| libwinpthread | MIT and a BSD-3 notice | Yes |

**Cannot be determined from this environment.** The files have no
licence text. These publisher hosts did not resolve from here:
sol.spacenvironment.net, spacewx.com, earth-info.nga.mil,
icgem.gfz-potsdam.de, aviso.altimetry.fr, static.sdo.esoc.esa.int,
ssd.jpl.nasa.gov, map.nrl.navy.mil, ccmc.gsfc.nasa.gov, gcc.gnu.org,
www.gnu.org, www.iausofa.org.

| Item | Needed for | The page to read |
|---|---|---|
| `nrlmsise00.f` (NRLMSISE-00 code) | Drag. Compiled into `libneptune`, needed to link. | NRL or CCMC distribution page |
| `JB2008.for` (Bowman) | Linked from `atmosphere.f90`. Needed to link even when JB2008 is off. | sol.spacenvironment.net/JB2008/license.html |
| `SOLFSMY.TXT`, `DTCFILE.TXT` (SET) | The JB2008 option only | as above |
| `hwm07.f90`, apex code, `hwm071308e.dat`, `dwm07b_104i.dat`, `apexgrid.dat` | Compiled in; the data for the wind option only | NRL HWM07 page; NCAR-HAO for the apex code |
| `egm2008.dat`, `egm96.dat` | Gravity (also the base for `ggm03s`) | earth-info.nga.mil |
| `eigen_gl04c.dat` | The EIGEN-GL04C option | icgem.gfz-potsdam.de |
| `fes2004_Cnm-Snm.dat` | The ocean-tide option | AVISO licence (`License_Aviso.pdf`) |
| `DE-430_Earth_J2000_SUN.dat`, `…_MOON.dat` | Sun and Moon | ssd.jpl.nasa.gov (JPL ephemeris terms) |
| `txys_interpolation.dat` | Every run | NEPTUNE-made from IERS series; IERS conditions |
| ESA `fap_day.dat`, `fap_mon.dat` | Not needed: SMS gives its own file | Not bundled |
| CelesTrak `EOP-All.txt` | Every run (5.8) | celestrak.org states no licence. SMS already ships CelesTrak's space weather under `LicenseRef-CelesTrak-terms`. |

**Consequence.** Three items that every NEPTUNE build needs
(NRLMSISE-00, JB2008 and HWM07 code) cannot be decided here. Without a
decision, `libneptune` itself cannot be bundled. This is the stop
condition of the brief (section 10). Q3 asks the owner for the way
forward.

### 10.5 Bundling and sizes

Every distribution carries the same compiled files in the package
folder `spacemissionstudio/_neptune/` (OD-1). The installers install the
platform wheel into their bundled Python, so they get NEPTUNE through
the wheel. Sizes, measured on the Phase 1 builds:

| Part | Linux `.deb` | Windows setup |
|---|---|---|
| Libraries (stripped): wrapper, `libneptune`, `libslam-Fortran` | 1.6 MB | 1.6 MB |
| Fortran runtime | 3.6 MB (`libgfortran`, `libquadmath`) | 3.6 MB (`libgfortran-5`, `libquadmath-0`, `libgcc_s_seh-1`), plus `libwinpthread-1` |
| Data for the supported options: three fields, Sun and Moon, the PN table, FES2004, HWM07 | 29.3 MB | 29.3 MB |
| CelesTrak `EOP-All.txt` | about 2.5 MB | about 2.5 MB |
| **Added, installed** | **about 37 MB** | **about 37 MB** |
| **Added, compressed** (the data compresses to 6.8 MB with xz) | **about 12 MB** | **about 12 MB** |

The JPL SPICE kernels of `work/data` (60 MB), the ESA files, the MSIS 2.0
file and NEPTUNE's sample EOP and activity files are not bundled. The
JB2008 files come only if their licence allows (Q3).

- **Installers:** `bundle_python.py` installs the platform wheel, as it
  installs the wheel today. The licence gate
  (`packaging/legal/components.json`) gets one component per row of
  10.4. The SBOM lists them.
- **Release checks:** section 10.6.
- **No run-time fetch:** NEPTUNE reads only bundled files and the files
  SMS gives it. The EOP update is a new `earth_orientation`-style
  download with consent (`network.PURPOSES` gets `neptune_eop` for
  `celestrak.org`).

### 10.6 Platform wheels (OD-2)

**The tag.** SMS loads NEPTUNE with `ctypes`. It has no CPython
extension module, so the wheel does not depend on the Python ABI. The
tag is `py3-none-<platform>`; `abi3` is not needed. `requires-python`
stays `>=3.14`.

| Platform | Wheel tag | Built on | Runtime vendored by |
|---|---|---|---|
| Linux x86_64 | `py3-none-manylinux_2_28_x86_64` | the `quay.io/pypa/manylinux_2_28_x86_64` image (gfortran of its GCC toolset) on `ubuntu-24.04` | `auditwheel repair` |
| Windows x86_64 | `py3-none-win_amd64` | MSYS2 MinGW64 on `windows-latest` | the build script copies the MinGW runtime DLLs next to the wrapper |
| Linux aarch64 (evaluated) | `py3-none-manylinux_2_28_aarch64` | the `manylinux_2_28_aarch64` image on `ubuntu-24.04-arm` | `auditwheel repair` |

- **How the wheel is made.** `setuptools` builds the package with
  `spacemissionstudio/_neptune/` as package data. The wheel is then
  retagged from `py3-none-any` to the platform (`wheel tags
  --platform-tag`) and repaired.
- **Measured: `auditwheel` with `ctypes` libraries.** A probe wheel with
  the wrapper, `libneptune` and `libslam-Fortran` (RPATH `$ORIGIN`) was
  repaired on Ubuntu 24.04. `auditwheel` copied `libgfortran` into
  `<package>.libs/` under a hashed name and set the RPATH. The wrapper
  loaded through `ctypes` from the repaired wheel. On Ubuntu 24.04 the
  tag was `manylinux_2_38`; the `manylinux_2_28` image gives
  `manylinux_2_28`. SMS needs glibc 2.34 anyway (Basilisk).
- **Windows.** `delvewheel` repairs the dependencies of extension
  modules. SMS has none, so the build script copies
  `libgfortran-5.dll`, `libquadmath-0.dll`, `libgcc_s_seh-1.dll` and
  `libwinpthread-1.dll` next to the wrapper. The binding calls
  `os.add_dll_directory` on that folder. M1 tests the load on a Windows
  runner without MSYS2 on `PATH`. Static linking of the runtime
  (`-static-libgfortran -static-libgcc`) is the fallback.
- **The sdist** stays pure Python. A build from the sdist (or a source
  checkout without `native/neptune/build.py`) gives SMS without NEPTUNE.
  NEPTUNE then shows as unavailable, with the reason (brief 6.5).
- **PyPI-style installs.** `pip install spacemissionstudio` picks the
  platform wheel on Linux x86_64 and Windows x86_64, so NEPTUNE works at
  once. On another platform (macOS, aarch64 without its wheel) pip falls
  back to the sdist: SMS installs and runs, without NEPTUNE. The
  release publishes no `py3-none-any` wheel any more; the sdist takes
  that role.

**Sizes** (zip deflate, measured):

| File | Today | With NEPTUNE |
|---|---|---|
| Wheel, Linux x86_64 | 9.5 MB (`py3-none-any`) | about 21 MB (+ 9.8 MB data, + 1.8 MB libraries) |
| Wheel, Windows x86_64 | the same any-wheel | about 21 MB (+ 9.8 MB data, + 1.9 MB libraries) |
| Wheel, Linux aarch64 | none | about 21 MB |
| `.deb` | about 450 MB | about 462 MB (+ about 12 MB) |
| Windows setup | about 395 MB (1.1.0) | about 407 MB (+ about 12 MB) |
| Installed size, each installer | about 1.65 GB | + about 37 MB |

**The release file set.** Today the release has 33 files, with one
wheel. The changes:

| Item | Today | With platform wheels |
|---|---|---|
| Wheels | 1 (`py3-none-any`, built on Linux) | 2: Linux x86_64 (in `SHA256SUMS-linux`) and Windows x86_64 (in `SHA256SUMS-windows`); 3 with aarch64 |
| Files in all | 33 | 34; 35 with aarch64 |
| `packages=(...)`; `test "${#packages[@]}" = 4` (`spacemissionstudio-release.yml:422-423`) | 4 | 5; 6 with aarch64 |
| The Windows job | installs the Linux wheel (`:246`) | builds and installs its own wheel |
| The wheel name check (`:107`, `:208`) | `py3-none-any` | the platform names |
| Smoke tests (Linux `:136-180`, Windows `:287-332`) | template 01 | template 01 and the NEPTUNE template; the provenance names the vendored `libneptune` |
| New smoke test | none | `pip install` of each wheel into a clean venv, offline, then one NEPTUNE run |
| Records that say "33 files" | `CLAUDE.md`, `docs/developer/releasing.md`, `packaging/README.md` ("eleven files", already out of date), `release_notes.py` | updated in M6 |

**Linux aarch64: the cost.**

- **Measured:** libslam, NEPTUNE and the wrapper cross-compile for
  aarch64 (gfortran 13). NEPTUNE's own `neptune-sa` ran under
  `qemu-aarch64` on its stock 14-day case. Against the x86_64 build of
  the same source and input: 4.9 cm after 1 day, 31.4 m after 14 days.
  This case has conical-shadow SRP without the boundary correction, so
  the step sensitivity of 11.1 applies.
- **CI:** GitHub's `ubuntu-24.04-arm` runners are free for public
  repositories; this repository is public. One build job (about the
  time of the x86_64 build) and one test job per release and per pull
  request that touches `native/`.
- **New work:** today SMS runs no test on aarch64 at all (only "from
  source"). An aarch64 wheel would need its own test job (Basilisk has
  an aarch64 wheel, `bsk-2.12.0-cp39-abi3-manylinux_2_28_aarch64`), one
  more release file, and the reproduction tolerance of 11.7.
- **Recommendation (Q17):** add the aarch64 wheel in M6, with a test
  job on `ubuntu-24.04-arm`. Leave it out if that test job cannot run
  the GUI tests there. The x86_64 wheels do not depend on it.

## 11. Test plan and the first measured numbers

Every number below comes from the prototype on Linux x86_64. Unless a
row says otherwise, the case is a circular orbit at 500 km altitude and
51.6° inclination. The epoch is 2025-01-15T00:00:00Z, the output step
60 s, the span 1 day. The scripts are on the scratch branch. The
numbers were measured at the tag `ecc0328` and again at the pinned
`9c4b4ca`, with the same result (section 0.1), except 11.1.

### 11.1 Wrapper fidelity (NEPTUNE called from SMS against `neptune-sa`)

The case is NEPTUNE's stock case: 14 days, 770 km, 1.3 kg, 0.01 m²,
degree 6 EIGEN-GL04C. Both sides have the same settings and the
tolerance 1 × 10⁻¹² / 1 × 10⁻¹³. The forces are switched one by one:

| Forces | Largest position difference in 14 days |
|---|---|
| Gravity only | 0.062 m |
| Gravity and Sun | 0.009 m |
| Gravity and Moon | 0.006 m |
| Gravity, Sun and SRP (conical shadow, no boundary correction) | 16.7 m |
| The same with the boundary correction, first 2 h (the wrapper then failed, section 4.3) | 0.002 m |
| Covariance (UVW variances) | the first records are identical in both output files |

**Reading:** the binding adds no error in units, frames or epochs; the
first points of every case are identical. A discontinuous force (the
shadow switch) makes the integrator path depend on where its steps fall.
A start epoch that differs by under 1 µs (Gregorian date against MJD)
then grows to 16.7 m in 14 days. With the boundary correction the two
agree to 2 mm.

**M1 acceptance:** fix the boundary-correction failure of
section 4.3. Then the fidelity test uses the correction and the
Gregorian epoch path. Its tolerance comes from the M1 measurement.

### 11.2 Two-body against Kepler

| Tolerance (relative / absolute km) | Largest position error in 1 day |
|---|---|
| 1 × 10⁻¹⁰ / 1 × 10⁻¹¹ (NEPTUNE's default) | 1.09 m |
| 1 × 10⁻¹¹ / 1 × 10⁻¹² (proposed default) | 0.14 m |
| 1 × 10⁻¹² / 1 × 10⁻¹³ | 0.015 m |
| 1 × 10⁻¹³ / 1 × 10⁻¹⁴ | 0.015 m |

Basilisk's RKF78 in the same case: 0.9 mm. The SMS test runs the
existing `two_body_validation.json` with NEPTUNE. Its proposed
tolerance is 0.3 m at the default tolerance, 2 × the measured 0.14 m.

### 11.3 Basilisk against NEPTUNE, gravity and third bodies

| Case | Largest difference (R, S, W) | Explained by |
|---|---|---|
| Two-body | 17.77 m (−0.08, 17.77, 0.00) | μ (17.96 m analytical) |
| Degree 2, NEPTUNE's EGM2008 | 9.79 m (0.00, 9.04, −3.76) | μ, C20 and C21/S21 of the two fields |
| Degree 2, GGM03S given to NEPTUNE | 17.53 m (−0.10, 17.53, −0.05) | μ |
| Degree 2, GGM03S, no frame bias rotation | 17.57 m (−0.10, 17.57, 0.00) | μ |
| Degree 20, NEPTUNE's EGM2008 | 9.67 m (0.01, 8.92, −3.74) | as degree 2 |
| Degree 20, GGM03S | 17.35 m (−0.10, 17.35, −0.002) | μ |
| Degree 20, GGM03S, Sun and Moon | 17.35 m | μ; the Sun and Moon effect is 89.520 m on both sides, equal to 0.3 mm |

### 11.4 Drag and radiation pressure

| Case | Basilisk effect | NEPTUNE effect | Difference |
|---|---|---|---|
| Drag (degree 20, NRLMSISE-00, the same `SW-All.txt`, C_D 2.2, 1 m², 100 kg), 1 day | 9 322.8 m | 9 483.1 m | 1.7 %, 160 m |
| SRP (with Sun and Moon), 1 day, final | 3.16 m | 5.79 m | 3.1 m |
| SRP, largest radial / cross-track | 4.268 / 0.559 m | 4.302 / 0.557 m | 0.8 % / 0.4 % |
| All forces, 1 day | | | 180.8 m |
| All forces, 7 days | | | 7 156 m (the drag difference grows with t²) |

**Not yet explained, and so a gate for M2:** the 1.7 % in drag and the
SRP along-track residual. Candidates: geodetic against geocentric
altitude, which F10.7 and Ap values each tool picks, the NRLMSISE-00
port, and the shadow models. The brief says a large unexplained
difference is more likely a mapping mistake. M2 compares the density
and the shadow function point by point (NEPTUNE can write both) before
the cross-check goes into a release.

### 11.5 Covariance

| Check | Measured |
|---|---|
| Two-body, 6 h, RK4, 60 s, against Φ P₀ Φᵀ (Φ from Kepler) | σ within 9.6 × 10⁻⁵ relative |
| Symmetry | 8.9 × 10⁻¹⁷ relative |
| Positive semi-definite | smallest eigenvalue / largest element ≥ 7 × 10⁻¹⁶ |
| Restart per 1 h chunk against one call | σ within 5.4 × 10⁻⁷ relative |
| Monte Carlo, 400 samples, degree 2, 6 h, P₀ = (100 m, 0.1 m/s)² | σ ratio (MC / linear): radial 0.997, along-track 1.036, cross-track 1.016; sampling error about 3.5 % |

### 11.6 Performance

| Case | Basilisk | NEPTUNE |
|---|---|---|
| 7 days, degree 20, drag, Sun, Moon, SRP, 60 s output | 10.0 s | 1.44 s (0.60 s initialisation, 0.84 s propagation with a call per output point) |
| 1 day, degree 20 | 1.35 s | 0.39 s |
| 14 days, the stock case, one call | not run | 1.66 s (`neptune-sa`: 4.9 s with its output files) |

### 11.7 The tests of Phase 2

| Test | Milestone | Tolerance from |
|---|---|---|
| Wrapper fidelity against `neptune-sa`, per feature | M1 | 11.1, measured again in M1 |
| Two-body against Kepler | M1, M2 | 11.2 |
| Basilisk against NEPTUNE, one perturbation at a time, then all | M2, M4 | 11.3, 11.4, after attribution |
| Covariance: symmetry, PSD, STM, round trip, Monte Carlo | M3 | 11.5 |
| Refusals: one per row of 7.3, the missing library | M2 | - |
| Forced failure (`stop`, crash, hang) leaves SMS running | M1, M5 | - |
| Progress split effect per template | M2 | 4.5 |
| Linux and Windows reproduction (`DEFAULT_RTOL = 1e-6`) | M1, M6 | measured in M1 |
| Golden files of the existing templates byte-identical | each | - |
| New NEPTUNE templates get golden files | M2, M3 | - |
| Performance on the reference case | M6 | 11.6 |

## 12. Milestones

The order of the brief, with one change: **M0 comes first.** M0 is not
code. It is the owner's decisions of section 14, above all the licences
(Q2, Q3, Q4). M1 builds and bundles code whose licence must be clear
first. Every milestone merges into the integration branch
`feature/neptune`. A final integration pull request brings it into
`develop`, as the brief says.

| Milestone | Scope | Pull requests | Acceptance | Size |
|---|---|---|---|---|
| M0 Decisions | The answers to Q1 to Q15; the licence pages read | none (this plan updated) | Every "cannot determine" row of 10.4 decided | owner |
| M1 Build, binding and wheels | `native/neptune/` (pins of 10.1, build script, SMS CMake file, wrapper); CI build from the pinned source on Linux x86_64 (manylinux image) and Windows x86_64 (MSYS2), no binary in git; the platform wheels with the vendored runtime (10.6) as CI artefacts; `binding.py`, `worker.py`, `availability.py`; the hazards of 4.3 (data link, boundary correction, epoch path); error table; the decisions file `docs/developer/neptune-decisions.md` | 4: build and CI; platform wheels; binding and worker; fidelity tests | Fidelity (11.1, new input format), two-body (11.2), forced `stop` and crash tests on Linux and Windows; each wheel installs in a clean venv and loads NEPTUNE; the sdist installs without it and SMS works | XL |
| M2 Orbit-only runs | Schema 10 and migration; `NeptuneService`; mapping (5); refusals (7.3); coverage check; EOP reference data; series (6); provenance and model registry; CLI and API; templates | 3: schema and refusals; service and mapping; reference data and provenance | The tests of 11.7 for M2; drag and SRP differences explained and recorded | XL |
| M3 Covariance | Inputs, checks, engine, series, OEM and OPM covariance blocks, a template with covariance | 2 | 11.5 as tests; CCSDS round trip | M |
| M4 Cross-check | `cross_check.py`, CLI, API, report, list of differences | 1 | One test per force; the report text | M |
| M5 GUI | Propagator choice, NEPTUNE block, covariance input (`ValueTable`), covariance plots, cross-check in **Results › Compare**, "Not used by NEPTUNE" labels, availability reason; screenshot harness | 2 | GUI tests; design-rule tests; screenshots | L |
| M6 Packaging and records | Installers from the platform wheels; the release workflow changes of 10.6 (wheels per platform, file counts, smoke tests); the aarch64 wheel if Q17 says yes; licence gate, notices, user manual, models page, compliance documents, README wording ("Basilisk computes every number"), CHANGELOG, "33 files" in the records | 3 | Release workflow dry run on all platforms; `check_drds.py`; offline install test of each installer and each wheel | L |

Sizes: M about 1 000 lines with tests, L about 2 000 to 3 000, XL more.

## 13. Risks

| Risk | Effect | Treatment |
|---|---|---|
| A licence of 10.4 forbids bundling the NRLMSISE-00, JB2008 or HWM07 code | No installer with NEPTUNE | Q3; ask the publishers; the alternative of Q3 (b) |
| The drag or SRP difference stays unexplained | The cross-check cannot be released | M2 gate; report to the owner with the measurements |
| Windows results differ from Linux | The reproduction test fails | M1 measures it; a tolerance per platform needs the owner's consent |
| The boundary-correction failure has no fix without a NEPTUNE change | SRP runs keep the step sensitivity of 11.1 | Report; keep the option off; document the measured effect |
| NEPTUNE's state handling changes in a later tag | The wrapper breaks | The pin; a fidelity test per update |
| A worker process per run is slow on Windows (spawn) | Longer short runs | Measure in M1; start the worker once per run, not per chunk |
| Data in the 1975 to 2050 window only | Old and far-future runs refused | The coverage check (5.8) |
| A new fixed difference: μ | The cross-check never reaches zero | Printed with its analytical value |

## 14. Questions for the owner

| # | Question | Recommendation |
|---|---|---|
| Q1 | Load NEPTUNE in a worker process instead of the GUI process (4.2)? | **Yes.** A `stop` cannot be made safe in the GUI process. The worker still calls the library directly. |
| Q2 | Build NEPTUNE with an SMS-owned CMake file that compiles NEPTUNE's unmodified source files except `alt2gph.f90` (NRLMSIS 2.0 licence)? | **Yes.** No other object uses it; no NEPTUNE file changes. |
| Q3 | How to decide the licences that cannot be determined here (10.4)? (a) The owner reads the listed pages, or allows the hosts for a session; (b) for an item that does not allow bundling: leave out the option (JB2008 files, EIGEN-GL04C, FES2004, HWM07 data), and for compiled code ask the publisher; (c) stop the feature. | **(a), then (b) per item.** NRLMSISE-00 and JB2008 code decide whether NEPTUNE can ship at all. |
| Q4 | Add `GPL-3.0-or-later WITH GCC-exception-3.1` (libgfortran, libgcc) to `packaging/legal/allowlist.txt`? Static linking of the runtime is the alternative, under the same licence. | **Yes, dynamic,** with the texts. |
| Q5 | Frame bias: hand the EME2000 state over as GCRF (identity), as SMS does for TLEs (5.3)? | **Yes.** Measured best agreement; stated in the models page. |
| Q6 | Default NEPTUNE tolerances 1 × 10⁻¹¹ / 1 × 10⁻¹² km (5.9)? | **Yes,** review in M2 with the numbers. |
| Q7 | A NEPTUNE gravity model `ggm03s` (default), built from Basilisk's GGM03S file (5.4)? | **Yes.** It removes the field difference from the cross-check. |
| Q8 | Accept the fixed μ difference (about 18 m per day in LEO) and print it in the report? | **Yes.** NEPTUNE has no μ key. |
| Q9 | Monte Carlo with NEPTUNE: refuse in the first version? | **Refuse;** cheap to add later (4.4). |
| Q10 | Eclipse and station access in NEPTUNE runs: (a) absent, (b) new Basilisk-free code, (c) a Basilisk replay (6)? | **(a) now, (c) later.** |
| Q11 | Refuse NEPTUNE when `drag_area_m2` ≠ `srp_area_m2` with both forces on? | **Yes;** never pick one area silently. |
| Q12 | (Decided by the owner, OD-3: the fork at `9c4b4ca`.) | - |
| Q13 | Cross-check as a run option (CLI flag, API call, GUI action), not a scenario field? | **Run option.** The scenario stays the same for both. |
| Q14 | (Decided by the owner, OD-2: platform wheels with NEPTUNE.) | - |
| Q15 | M0 before M1 (the licence decisions first)? | **Yes.** |
| Q16 | Fork libslam into the owner's account too, so that every compiled source is under the owner's control (10.1)? OPI and pFUnit are not compiled. | **Yes,** libslam only. |
| Q17 | Ship a Linux aarch64 wheel (10.6)? | **Yes, in M6,** with a test job on `ubuntu-24.04-arm`; otherwise leave it out. |

## 15. Decisions taken without asking

These follow the brief or the simplest option. Phase 2 records them in
`docs/developer/neptune-decisions.md`.

- **N-1:** The thin wrapper, not OPI (4.1).
- **N-2:** NEPTUNE sits beside `SimulationService` with the same
  `run`/`run_live` contract and a dispatcher (3.1).
- **N-3:** Field names `sim_settings.propagator`, a top-level `neptune`
  block, `spacecraft[i].initial_covariance` (7.1).
- **N-4:** Output on Basilisk's TDB grid, converted to UTC for NEPTUNE
  (5.2).
- **N-5:** SMS gives NEPTUNE its own space-weather file (5.6) and a new
  EOP reference file (5.8); NEPTUNE's sample data files are not used.
- **N-6:** Progress by chunks with a restart; the effect is measured
  and stated (4.5).
- **N-7:** One run per worker process (4.4).
- **N-8:** The production files go under `SpaceMissionStudio/native/`
  and `spacemissionstudio/engine/neptune/`.
- **N-9:** The covariance input units are m and m/s; the exports use the
  CCSDS units (km).
- **N-10:** The compiled files live inside the package
  (`spacemissionstudio/_neptune/`), so the wheel and both installers
  carry them the same way (OD-1, OD-2).
- **N-11:** The wheel tag is `py3-none-<platform>` (no extension
  module); `auditwheel` vendors the Linux runtime, the build script
  copies the Windows runtime (10.6).

Phase 1 used none of the owner's authorisations of brief section 4: it
added no dependency and changed no workflow.

## 16. What was not verified

- **A run on Windows.** The build cross-compiles; no Windows run was
  possible here (10.3).
- **The licences of 10.4** that need the publishers' pages.
- **The cause of the drag and SRP differences** (11.4).
- **The cause of the in-process boundary-correction failure** (4.3).
- **A segmentation fault and a hang** in the worker: only the `stop`
  case was forced. The design treats them the same way (4.2).
- **Long runs:** the longest prototype run was 14 days. The coverage
  check and the tolerance behaviour of runs of months are M2 work.
- **The time-variable gravity terms** with `ggm03s` over long spans
  (5.4).
- **The GUI.** Nothing was built for it in Phase 1.
- **The Windows wheel.** Loading the vendored MinGW runtime from a wheel
  on a clean Windows machine (10.6).
- **A native aarch64 run.** The aarch64 build ran only under
  `qemu-aarch64`, and only as `neptune-sa`, not through the wrapper.
- **Wrapper fidelity at `9c4b4ca`.** The `neptune-sa` input format
  changed there; 11.1 was measured at the tag.
