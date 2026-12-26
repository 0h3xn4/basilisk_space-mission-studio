## Firmware in the loop: the compiler in the installers (slice FIL-22)

- New `test_bundle_zig.py`: the Linux cut keeps musl and the kernel
  headers and drops glibc, and the Windows cut keeps MinGW-w64 alone.
  `NOTICES.txt` holds each licence text, a changed wheel is refused and
  the pins are zig 0.17.1's. The installers and workflows carry and
  check the compiler.
- New in it, with Basilisk and zig: the installed check builds the
  reference firmware and passes RW-01 and RW-02.
- New in `test_fil_compilers.py`: zig's probe with an empty cache says
  it is the first use.
