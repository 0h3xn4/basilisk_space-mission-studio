## The SIL pipe link (FP-1 to FP-4, slice FIL-06, 2026-12-20)

Slice FIL-06 of the firmware-in-the-loop plan adds the address `pipe:`
of decision FIL-3. The design is in
`docs/developer/firmware-in-the-loop-design.md`, sections 6.4 and 12.2.

- **FP-1 Two dedicated handles, never standard input or output.** The
  simulation makes two pipes and passes the program's ends as new
  handles (`pass_fds` on Linux and macOS, a handle list on Windows). The
  address names their numbers. The C side refuses 0, 1 and 2. **Why:**
  the design asks that the harness moves the frame handles away from
  standard input and output before user code. With handles that are
  never there, nothing needs to move, and the program's `printf` goes
  to its log as before.
- **FP-2 The simulation side reads and writes in two threads.** Windows
  cannot wait on a pipe with `select`. A reader thread keeps what
  arrives, so a program that is blocked writing never holds up a send.
  A writer thread gives a send the time limit it has on a socket. The
  limit counts from the last bytes the program took or sent, and each
  thread closes its own handle. **Why:** one code path on every
  platform, tested by the Linux and the Windows CI; a handle closed
  under another thread could be given to another file meanwhile.
- **FP-3 The C side marks both handles close-on-exec and ignores
  `SIGPIPE`.** **Why:** a program that the flight software starts must
  not hold the link open; a write after the simulation has gone must
  fail, as on a socket with `MSG_NOSIGNAL`, and not end the program.
- **FP-4 The socket stays the default; the simulation chooses `pipe:`.**
  `fsw_transport_connect` in `fsw_transport_socket.c` sends a `pipe:`
  address to `fsw_transport_pipe_connect`. An export from before this
  version has no pipe code, so `sil` keeps `auto`. The app's own builds
  of an older export still work: `fil/export_build.py` compiles the pipe
  file only when the export has it. **Why:** old exports keep running,
  as the backlog item asks.
