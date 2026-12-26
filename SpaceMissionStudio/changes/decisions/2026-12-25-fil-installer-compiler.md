## Firmware in the loop: the compiler in the installers (slice FIL-22)

- **FC22-1 `packaging/bundle_zig.py` pins the zig wheel by its URL and
  SHA-256, not in `constraints-hashes.txt`.** **Why:** that file
  constrains the bundled Python's packages and is made from
  `constraints.txt`. zig is no package the app imports, and a pin there
  would count as one in the dependency checks. The wheel still comes
  from PyPI, so the release needs no new download host.
- **FC22-2 The cut keeps what the app builds and nothing else.** On
  Linux that is musl and the kernel's headers for 64-bit and 32-bit x86
  and for Arm, which the 32-bit build and `fil size` use. On Windows it
  is MinGW-w64. The C++ libraries, the sanitiser, the unwinder, lldb and
  the documentation go. **Why:** the owner's answers to Q2 and Q3, and
  no LGPL file ships.
- **FC22-3 The licence texts travel with the tree, in `NOTICES.txt`.**
  The `.deb` also copies it to `/usr/share/doc/spacemissionstudio/compiler`
  and names the parts in its copyright file. The GPL version 2 text that
  the kernel headers' note refers to is in
  `packaging/legal/texts/zig`. **Why:** each licence asks for its text
  with the copy. `THIRD_PARTY_NOTICES` stays as it is: a pip
  installation gets no compiler.
- **FC22-4 Every installer is checked by building the reference firmware
  with its own compiler.** `packaging/check_bundled_compiler.py` runs
  with the installed Python, builds it and passes RW-01 and RW-02. Both
  release jobs and the Windows installer workflow run it. **Why:** the
  design's install test, and a cut that drops a needed file shows there.
- **FC22-5 The `.deb` grows by 45.7 MB, or 10.1 %.** A local build of
  2.31.0 with the compiler is 497 189 204 bytes; the published 2.31.0
  `.deb` is 451 508 216 bytes. zig's first build from the `.deb`'s tree
  took 34.5 s. **Why:** the design's estimate was +10.5 %. The setup
  program's size comes from the Windows installer workflow's first run.
- **FC22-6 The compiler search says when zig's cache is empty.** The
  step reads "Preparing the bundled compiler (first use)". **Why:** the
  probe then waits about 40 s while zig builds its C library (design
  section 16).
