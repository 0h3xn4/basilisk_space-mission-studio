### Added

- **Build firmware with your own Makefile or CMake project (SW-20).**
  Software › Firmware › Setup has "Own build commands" and "Program they
  make". The app shows the exact commands and the folder before it runs
  them, and asks again when either changes. They run in a copy of your
  folder. The app gives your build its own files as a CMake list and a
  Makefile list. `fil build`, `fil test` and `sil --wheel-firmware` take
  `--run-build-commands`.
