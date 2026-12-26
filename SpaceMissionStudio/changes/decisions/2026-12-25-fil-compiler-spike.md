## Firmware in the loop: the bundled compiler spike (FC3-1 to FC3-3, 2026-12-25)

Slice FIL-03 of `docs/developer/firmware-in-the-loop-design.md`
(section 10.6 holds the numbers). Script
`scripts/fil_compiler_spike.py`.

- **FC3-1 zig 0.17.1 from its PyPI wheel stays the bundled compiler.**
  On Linux the cut tree is 47.0 MB as `tar.xz -6`, against 59.6 MB for
  the full tree. The owner's answer to Q2 accepts this size.
- **FC3-2 The Linux tree ships no glibc.** It keeps musl (MIT) and the
  kernel's user headers (with the syscall note), and the app builds
  static musl programs: the owner's answer to Q3. The app's probe, the
  reference firmware and four bench cases work with it.
- **FC3-3 The first use takes about 25 s, then a compile takes about
  half a second.** zig builds its C runtime into its cache once. Slice
  FIL-22, which ships the compiler, adds the job text for the first use
  (design section 16). The Windows numbers come from the same script on
  the Windows CI runner, with that slice.
