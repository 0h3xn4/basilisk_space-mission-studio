### Added
- **Watch a SIL run in ground software.** **Telemetry to UDP port** on the
  SIL form, or `sil --telemetry-port PORT`, sends the run's messages live as
  CCSDS space packets to this computer. Yamcs, COSMOS or Open MCT can read
  them with the export's `icd.xtce.xml`. It is off by default (SW-21).
