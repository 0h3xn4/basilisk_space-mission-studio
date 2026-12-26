### Added

- **The SIL link can be a pipe** (firmware in the loop, slice FIL-06).
  The new address `pipe:<read>,<write>` gives the program two inherited
  pipe handles instead of a socket, so the link needs no network. What
  the program prints goes to its log, never into the frames. Choose it
  with `sil --transport pipe` or **Link › Pipe, no socket** on the SIL
  form. Exports written from this version on carry
  `generated/fsw_transport_pipe.c` and accept the new address; older
  exports keep their socket, which stays the default.
