## Device interfaces and the wheel's motor drive (FI-1 to FI-8, FD-1 to FD-4, slices FIL-12 to FIL-14, 2026-12-20)

Slices FIL-12 to FIL-14 of the firmware-in-the-loop plan (design
sections 7, 8.2 and 8.4, decisions FIL-3 to FIL-5 and FIL-10).

- **FI-1 The generators write C from Python text, not from template
  files.** `fil/codegen.py` writes the header, the stub, the glue, the
  host and the ICD. **Why:** no new package data; the harness files come
  from the export's templates as they are.
- **FI-2 One port per group.** The configuration and the inputs are
  input ports, the outputs an output port, the telemetry a telemetry
  port, each named after its group. The simulation writes the
  configuration at `RESET` and sends it with the flag 0 at each step.
  **Why:** SIL contract version 1 already carries a port written only at
  reset (design section 6.4); no new frame.
- **FI-3 Every output must be written in each step.** Before each step
  the glue fills the outputs with the byte 0xA5. A field that still
  holds it after the step makes the step "not written": the port's
  written flag is 0. The telemetry is set to 0 before each step and is
  always written. **Why:** design section 8.2; a firmware that forgets an
  output must not pass with last step's value.
- **FI-4 A firmware program links the pipe link only.** `fil_host`
  refuses a socket address, and it sets the guard's limits before any
  firmware code. **Why:** no network code in the program at all
  (decision FIL-12).
- **FI-5 The wheel's inputs get one spare field, `reserved_0`.** **Why:**
  the ten inputs of design section 8.2 are 44 bytes. The 8-byte
  `time_ns` aligns the struct to 8 bytes, so 4 bytes of padding follow. A named spare field (always 0) keeps the rule "no padding".
- **FI-6 The header checks its own struct sizes.** Each struct has a
  `typedef` that fails to compile when `sizeof` differs from the
  layout. The test compiles it for a 32-bit x86, a 64-bit x86 and a
  Cortex-M4 target. **Why:** a firmware for another target finds a size
  difference at its first compile.
- **FI-7 A build can add the app's own files to the snapshot**
  (`BuildSpec.extra_files`, under `fil_gen/`). They are hashed and keyed
  like the user's files. A user file of the same path is refused.
  **Why:** the user's folder is never written to (decision FIL-7).
- **FI-8 A device build defines `_POSIX_C_SOURCE=200809L` on Linux and
  macOS.** **Why:** the harness's step timer uses `clock_gettime`, which
  strict C11 hides; without it the harness does not compile with
  `-std=c11`.
- **FD-1 The torque is `k_t` times the step's mean current.** The drive
  solves the winding exactly over the step, so the mean is exact. The
  current at the end of the step is the state and what the sensor
  reads. **Why:** the torque is held over the step, so it must carry the
  step's charge; the end current would lead by half a step.
- **FD-2 `k_e` may be 0.** `k_t`, `R` and the driver's current limit must
  be more than 0. **Why:** `k_e = 0` is the ideal check of the backlog
  item (the drive equals `motorVoltageInterface` with the gain `k_t/R`).
- **FD-3 Current control ignores the inductance.** The drive's own loop
  follows the set point with the lag `tau_i` (0: ideal), and the bus
  headroom limits it. The applied voltage is `R*i + k_e*omega`. **Why:**
  design section 8.4 models the inner loop as a first-order lag.
- **FD-4 Off is no current.** The bridge is open and the wheel coasts.
  **Why:** design section 8.4; freewheel diode currents are not modelled,
  and the plant's assumptions list will say so (slice FIL-18).
