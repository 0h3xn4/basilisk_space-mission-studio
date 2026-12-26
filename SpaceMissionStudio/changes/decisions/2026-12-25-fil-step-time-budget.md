## Firmware step-time budget (slice FIL-41)

- **BG-1 The scale is an option of the criterion.** `scale` says how
  many times slower the device runs the code, and defaults to 1.
  **Why:** the report row then shows the number it was judged with, and
  no schema field is added.
- **BG-2 Overruns come from the program's own step time.** The run's
  deadline stays as it is. **Why:** a deadline of the device period
  divided by the scale would also count the host's link time, which the
  device does not have.
- **BG-3 The device period comes from the steps.** The option
  `period_us` overrides it. **Why:** a criterion can then be judged on
  any series with a time column.
- **BG-4 `fil size` compiles the user's files only, with `-Os`, and
  does not link.** **Why:** the glue and host stay on the computer. A
  link needs the target's start-up code and linker script, which the
  user's own build has.
- **BG-5 The size needs zig, and nothing else is tried.** **Why:** only
  zig compiles for these targets out of the box. Until the installers
  carry it (slice FIL-22), the command takes `--zig` or a zig on the
  PATH. The test runs where zig is found.
- **BG-6 The headers are musl's for each target.** **Why:** the code can
  then include `<math.h>` and `<string.h>`. Compiling does not link the
  C library, so its size is not counted.
- **BG-7 RW-11 checks `budget_overruns` with a scale of 1.** **Why:** it
  passes for any code that fits the period on the host, and the user
  raises the scale to the device's.
