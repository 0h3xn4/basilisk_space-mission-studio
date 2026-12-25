### Added

- **Body-fixed antennas, store-and-forward and link contacts on links**
  (follow-up FU-XL, decisions XL-7 to XL-9, schema version 19). On
  **Scenario › Links**, an end of a link that is a spacecraft can have
  an antenna fixed to its body (boresight and half-power beamwidth): the
  link's margin then loses 12 (angle / beamwidth)² dB, read from the
  run's attitude (`link.<name>.pointing_loss`). A link can forward the
  data its transmitter received over another link: it sends only what
  came in and records what waits on the relay (`link.<name>.stored`).
  The Timeline lists each contact of a link, with the data sent in it.
