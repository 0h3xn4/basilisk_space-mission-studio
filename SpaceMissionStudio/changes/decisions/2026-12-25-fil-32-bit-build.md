## Firmware 32-bit build (slice FIL-40)

- **W32-1 The 32-bit build is zig's 32-bit target of the same processor
  family, or `-m32` for GCC and Clang.** x86-64 becomes
  `x86-linux-musl`, aarch64 becomes `arm-linux-musleabihf`, and Windows
  gets `x86-windows-gnu`. MSVC is refused before the build starts.
  **Why:** the program must still run on this computer, and zig brings
  its own 32-bit C library. The x64 MSVC tools build no 32-bit program.
- **W32-2 The word size is a build option, `word_bits`, and only a
  32-bit build adds it to the build key.** **Why:** every build of
  before keeps its key, so no build is made again after the update.
- **W32-3 It is a command-line option for now: `fil test
  --also-32-bit`.** **Why:** the Firmware page builds and runs one
  program per project. A second program there needs its own controls,
  which can come with the acceptance slice.
- **W32-4 The report keeps the 32-bit results in an optional
  `word_size` entry, and the report version stays 1.** It holds the
  build key, the program's hash, each case's verdict and each
  criterion's value. **Why:** a reader of version 1 skips an entry it
  does not know, and a report without it reads as before.
- **W32-5 A 32-bit case that fails, or a 32-bit build that cannot be
  made, gives exit status 5.** **Why:** the user asked for the check, so
  a CI job must not pass when it fails.
- **W32-6 The test firmware wraps a `long` of nanoseconds, not an
  `int`.** It holds the drive off after 2.147 s where `long` has 32
  bits. **Why:** `int` has 32 bits in both builds on every computer the
  app supports, so it shows no difference. The product is unsigned, so
  the wrap is defined behaviour and no compiler can drop it. On
  Windows, `long` has 32 bits in both builds, so the test is skipped
  there.
- **W32-7 The fixed-point checks belong to `fil size`, not to the test
  report.** **Why:** they compile for a microcontroller and run
  nothing, as `fil size` does. The report holds what a run showed.
- **W32-8 Their default target is the Cortex-M0+.** **Why:** it has no
  floating-point unit, so every `float` and `double` operation is a call
  that the object file names. On a Cortex-M4 a `float` add is one
  instruction and would not show.
- **W32-9 The calls come from the object's symbol table: the names it
  uses but does not define.** Arm's run-time helpers, the compiler run
  time's soft-float names and the `<math.h>` functions count.
  **Why:** the object is not linked, so these names are exactly the
  calls the code makes. No `nm` is needed, which Windows lacks.
- **W32-10 Any conversion finding or floating-point call gives exit
  status 5.** **Why:** an explicit cast silences a conversion warning,
  so code that is meant to be fixed point can always pass.
