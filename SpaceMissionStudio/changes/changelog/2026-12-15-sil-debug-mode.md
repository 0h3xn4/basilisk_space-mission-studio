### Added

- **Debug your flight software in the loop** (FSW review SW-07,
  FSW-UX-16). `spacemissionstudio sil --debug` removes the handshake
  and step time limits and the deadline, so a program can stop at a
  breakpoint for as long as you need, and prints its process ID with a
  command to attach a debugger (`gdb -p`, `lldb -p`, Visual Studio or
  `windbg`). In a terminal it waits for Enter before the run starts.
  `--wrapper "gdb --args"` (or `"lldb --"`, `"valgrind"`) starts the
  program through that command, in your terminal. Debug mode refuses
  `--deadline-ms`. The Run SIL dialog gets the option in a later change.
