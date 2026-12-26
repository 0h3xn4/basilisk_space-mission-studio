## Firmware in the loop: the attitude flight software built in the app (FA8-1 to FA8-6, 2026-12-25)

Slice FIL-08 of `docs/developer/firmware-in-the-loop-design.md`
(sections 11.1 and 13.2). Modules `fil/attitude.py`,
`fsw_export/generate.py` (`adapter_part`) and `commands/firmware.py`.

- **FA8-1 Your files define the adapter's entry points.** They do so as
  the export's `adapter/fsw_adapter.c` does: `fsw_init`, `fsw_reset`,
  `fsw_step`, the name, the digest and the step. So a project moves
  from the export's adapter folder to the app without a change.
  `source.entry` must stay empty, and a name there is refused.
- **FA8-2 Each build captures the ports again.** The capture records two
  steps: the build needs the ports, the layouts and the constants, not
  a trace. A scenario change thus changes the adapter part, and with it
  the build key.
- **FA8-3 The build defines `_DEFAULT_SOURCE`.** It gives the harness
  `clock_gettime` and the sockets, and code in Basilisk's style keeps
  `M_PI`. `_POSIX_C_SOURCE` would hide `M_PI` even with `gnu99`. On
  Windows the build links `ws2_32`.
- **FA8-4 The adapter part goes under `fil_gen/`.** It sits in the
  build's snapshot, never in your folder, and a file of yours there is
  refused. Each file is the export's own, byte for byte. A warning in
  one of them is the app's bug. So the socket link's send and receive
  lengths now take the platform's type, which is clean under the
  embedded warnings.
- **FA8-5 A program that the app built needs no trust tick.** That holds
  when it lies in the app's data folder and has the SHA-256 that its
  `build.json` records. A program picked or built elsewhere needs the
  tick, as before. This covers an export's builds (slice SW-06) too.
- **FA8-6 `fil test` waits for the closed loop.** The attitude flight
  software has closed-loop cases only, and they come with slice FIL-19.
  So `fil test` refuses its project, and so does `--device`. `fil build`
  prints the `sil` command instead.
