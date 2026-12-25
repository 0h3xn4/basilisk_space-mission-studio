## Firmware in the loop: the transparency hooks (FT23-1 to FT23-5, 2026-12-25)

Slice FIL-23 of `docs/developer/firmware-in-the-loop-design.md`
(section 14). Module `fil/lineage.py`.

- **FT23-1 A new producer, `external_program`.** A series that a program
  outside the app wrote has it, with the program's SHA-256
  (`program_sha256`), the port group and the field. Only such a record
  carries the SHA-256, so every other lineage record keeps its keys.
- **FT23-2 Each firmware series gets its lineage.** The firmware's
  outputs and telemetry are the program's. The drive's series are the
  app's `MotorDrive`, the wheel's and the encoder's speeds are Basilisk
  messages, and the inputs are the device model's. `fil_report.json`
  writes them per case (ICD 5.3.3.13).
- **FT23-3 The run record gets a `firmware` block.** A closed-loop run
  records the interface, each wheel's program and SHA-256, the steps and
  the isolation in force. Every other run's record is as before.
- **FT23-4 Two hooks wait.** These are the build journal of the drive
  and the firmware as a node of the pipeline. Both need the bench and the
  closed loop to build through the journal. They come with the later
  phases' shared work (section 15.2).
- **FT23-5 The closed loop now has both hooks (2026-12-25).** Its run
  keeps a build journal, where each drive parameter names its source:
  the project's plant field or the drive's default. The journal names
  each wheel's program by its SHA-256 and build key. The run's
  `pipeline.json` record marks the firmware model with
  `external_programs`. **Why:** the closed loop builds through the
  service, which keeps the journal and the record. The bench has no
  pipeline record, so its run keeps the report's lineage alone.
