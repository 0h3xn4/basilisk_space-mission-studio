## Firmware in the loop: inputs as bus frames (slice FIL-43)

- **FR-1 SIL contract version 2 adds variable-length ports, and nothing
  else.** A port's flags byte in `HELLO` marks it variable. A written
  variable port carries a uint32 length and its bytes. **Why:** decision
  FIL-3 reserved version 2 for this. Several rates and fault frames wait
  until a slice needs them.
- **FR-2 The program chooses the version, and the simulation answers in
  it.** A program with a variable port says `HELLO` in version 2, any
  other in version 1. Every later frame carries that version. **Why:**
  version 1 programs and old exports keep running unchanged, which is
  what the slice must prove.
- **FR-3 Only the inputs arrive as a frame.** The configuration stays a
  struct port, and the outputs and telemetry stay as they are. **Why:**
  on a spacecraft the commands come over the bus. The configuration
  stands for values built into the firmware.
- **FR-4 Three buses: CAN with ISO-TP, UART with a CRC, CCSDS space
  packets.** CAN frames are SocketCAN `can_frame` records with no flow
  control. The UART frame is `EB 90`, a length, the payload and a
  CRC-16/CCITT-FALSE. The space packet is a telecommand with the
  project's APID and a CRC like the PUS packet error control. **Why:**
  the design names these three, and each has one common, documented
  form.
- **FR-5 The build generates a decoder for the project's bus only.**
  `fil_frames.c` and `fil_frames.h` follow the Python decoder's rules.
  A test checks that they agree on good and broken frames. **Why:** a
  firmware without its own parser still runs, and the embedded warning
  profile allows no unused code.
- **FR-6 The user may name their own parser in `source.entry.parse`.**
  It fills the inputs from the frame's bytes and returns 0 when the
  frame was good. **Why:** the design asks that the firmware's parser
  decode the frame, and many firmwares have one already.
- **FR-7 A frame that does not decode keeps the last good inputs.**
  **Why:** that is what a device does with a broken frame. The firmware
  sees stale inputs, which its checks should notice.
- **FR-8 The project's `bus` is an optional field of the firmware
  section.** It is left out when unset. **Why:** the firmware section
  is not released yet, so the field needs no schema step.
