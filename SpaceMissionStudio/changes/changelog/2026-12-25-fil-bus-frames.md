### Added

- **Firmware in the loop: inputs as bus frames.** A firmware project
  can name a `bus` in the scenario file: CAN with ISO-TP, UART with a
  CRC, or CCSDS space packets. The bench then sends each step's inputs
  as one frame of that bus. The build adds a decoder for it, or calls
  your own parser named in `source.entry.parse`. Such a program speaks
  SIL contract version 2, which adds ports of variable length. Programs
  built without a bus still speak version 1.
