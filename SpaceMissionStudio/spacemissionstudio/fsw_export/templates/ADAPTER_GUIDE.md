# Running your own flight software in the loop

The adapter puts flight software of your own, written in C or callable
from C, behind the same ports as this export. For flight software in
Python or C++, start from "Python" or "C++" below. SpaceMissionStudio can then
fly it against the Basilisk dynamics and compare it, step by step, with
the Basilisk modules the export came from. The protocol is in
`SIL_CONTRACT.md`. You do not need to read it to use the adapter.

## What you get

| File | |
|---|---|
| `adapter/fsw_adapter.c` | **The file you edit**: `fsw_init`, `fsw_reset`, `fsw_step`, your name and step |
| `adapter/fsw_adapter.h` | Generated: the input, output and telemetry payload structs and their written flags, and the configuration constants the exported modules use (`fsw_adapter_constant_*`) |
| `adapter/fsw_adapter_ports.c` | Generated: the port tables (names, types, sizes, layout hashes) and the glue between the structs and the SIL harness |
| `host/fsw_host.c`, `generated/fsw_sil.c` | The same harness the export uses, built as `fsw_adapter_host` |

The payload types are Basilisk's own (`basilisk/architecture/msgPayloadDefC/`).
The layout check that the simulation runs before the first step makes
sure their binary layout is the one the simulation uses.

## Steps

1. **Call your code** from `adapter/fsw_adapter.c`:
   - `fsw_init()` once, when the run starts: initialise.
   - `fsw_reset(t)` once, after the simulation's own reset:
     `fsw_adapter_inputs` then holds the inputs written at reset (see
     `fsw_adapter_inputs_written`).
   - `fsw_step(t)` once per step: read `fsw_adapter_inputs`, run one step,
     then set every command in `fsw_adapter_outputs` and its flag in
     `fsw_adapter_outputs_written` to 1. Telemetry is optional; what you
     set there is compared too.

   Keep `fsw_rate_ns` at the step your software runs at. The simulation
   refuses a different one.
2. **Add your sources** to the `fsw_adapter` library in `CMakeLists.txt`
   (`add_library(fsw_adapter STATIC ...)`), or link your own library into
   it with `target_link_libraries(fsw_adapter PUBLIC <yours>)`.
3. **Build**:

   ```sh
   cmake -S . -B build
   cmake --build build
   ctest --test-dir build           # includes adapter_ports: the adapter starts and lists its ports
   ```

4. **Check it offline** against the recorded Basilisk run:

   ```sh
   ./build/fsw_adapter_host replay tests/data/replay_inputs.trace /tmp/out.trace \
       --expect tests/data/replay_expected.trace --rtol 1e-6 --atol 1e-9
   ```

   It prints the largest difference per output and telemetry port.
5. **Run it in the loop**: in SpaceMissionStudio, choose **SIL** beside
   **Run**, press **Run**, and pick
   `build/fsw_adapter_host` (`build\Release\fsw_adapter_host.exe` on
   Windows). From the command line:

   ```sh
   spacemissionstudio sil scenario.json --spacecraft <name> --binary build/fsw_adapter_host
   ```

   The comparison panel then shows each signal's residual against the
   Basilisk modules, the round-trip and execution times, and any dropped
   steps.

## As generated

The template builds and runs, but sets no command. In the loop the
actuators then stay at zero, and the comparison lists the outputs as not
provided. That shows the link works before any of your code is in.

## Python

`python/fsw_starter.py` is the file you edit. It needs no build and no
Python installation: SpaceMissionStudio runs it with its own Python,
which has NumPy.

1. **Write your class** in `python/fsw_starter.py`. `reset` runs once and
   `step` once per step. The file's first lines list every port and its
   fields; `ICD.md` gives their units.

   ```python
   class FlightSoftware:
       def reset(self, inputs, time_s):
           self.steps = 0

       def step(self, inputs, outputs, time_s):
           message = inputs["<input port>"]    # None until the simulation writes it
           if message is not None:
               outputs["<output port>"].<field> = [...]
   ```

   An array field is a list. A shorter list sets its first elements.
   An output counts as written once you use it by name, and it keeps
   its values until you change them.
2. **Check it offline** against the recorded Basilisk run:

   ```sh
   python3 python/fsw_starter.py replay tests/data/replay_inputs.trace /tmp/out.trace \
       --expect tests/data/replay_expected.trace --rtol 1e-6 --atol 1e-9
   ```
3. **Run it in the loop**: pick `python/fsw_starter.py` as the program, or
   give it to `spacemissionstudio sil ... --binary`.

An exception stops the run. The simulation shows its text, and the
program output shows the line. `sms_sil.debug("name", value)` plots a
value of your own ("Debug values" below).

`python/fsw_ports.py` (the ports) and `python/sms_sil.py` (the protocol)
are generated. Both use the standard library only, so the folder also
runs with a Python of your own, 3.9 or later.

## C++

`cpp/fsw_starter.cpp` is the file you edit: a class with `reset` and
`step`. `fsw::inputs`, `fsw::outputs` and the written flags are the
structs of `adapter/fsw_adapter.h`.

```sh
cmake -S . -B build -DFSW_BUILD_CPP=ON
cmake --build build
```

This builds `fsw_cpp_host`, which replays and runs in the loop as
`fsw_adapter_host` does. Add your own sources to it in `CMakeLists.txt`
(`add_executable(fsw_cpp_host ...)`). A C++14 compiler is enough. An
exception that leaves your code stops the run, and the simulation shows
its text.

## Your files and the next export

Exporting again into this folder replaces every generated file, the
starters included. Copy the file you edit to a folder of your own first.
A Python starter needs `sms_sil.py` and the new `fsw_ports.py` beside it.

## Debug values

Call `fsw_debug("name", value)` (declared in `fsw_scheduler.h`) anywhere
in your code to watch a value of your own. Each call writes one line
`SMSDBG <timeNs> <name> <value>` to standard output, stamped with the
step being run. SpaceMissionStudio plots each name as a series of the
run, in the Flight software group. The lines leave the frames and the
comparison as they are.

A name keeps letters, digits, `_` and `.`; any
other character becomes `_`. The harness in `generated/fsw_sil.c`
implements `fsw_debug`. On the target, give your own version, or an
empty one.

## Ground tools

`icd.json` holds the interfaces of `ICD.md` as data, for scripts.
`icd.xtce.xml` describes one CCSDS space packet per port in XTCE 1.2, the
format ground software such as Yamcs reads. Each packet is:

| Bytes | |
|---|---|
| 6 | the CCSDS primary header; the application process identifier (APID) is `ccsds_apid` in `icd.json` |
| 8 | the simulation time [ns], as the secondary header |
| 1 | 1 once the port has been written |
| the rest | every field in the order of `ICD.md`, big-endian, without padding |

## Another language or another link

Any program that follows `SIL_CONTRACT.md` can be run in the loop: it
does not have to be built from this folder. For a serial line or a UDP
link, write your own implementation of `generated/fsw_transport.h`. It
replaces `generated/fsw_transport_socket.c` and
`generated/fsw_transport_pipe.c`. The protocol code does not change.
