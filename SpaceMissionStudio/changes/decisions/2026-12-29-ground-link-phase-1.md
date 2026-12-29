## The ground link, phase 1: trial and design (GL-1 to GL-10, 2026-12-29)

The owner's brief is `docs/ground-link/GROUND_LINK_BRIEF.md`. The design is
`docs/ground-link/GROUND_LINK_PLAN.md`, the measurements are in
`docs/developer/ground-link-trial/`. Nothing of it is in the app. The owner
decides the questions of the plan's section 14 before phase 2. These are the
choices of the design where the brief says nothing:

- **GL-1 The link is a Basilisk extension.** Nothing else acts in a step
  without Python and without a change to Basilisk.
- **GL-2 The packet time is a CCSDS unsegmented time code** (CUC, 4 + 3
  octets, from 1958 TAI), then the fields of today. Yamcs and a second reader
  both read it from the XTCE file alone.
- **GL-3 Version 1 stays.** The export's `icd.xtce.xml` and the packets of
  `--telemetry-port` keep their bytes, so no golden file changes.
- **GL-4 Commands act through Basilisk messages only.** They never write into
  a module.
- **GL-5 A command belongs to the first step that finds it.** The record has
  the time of this step in whole nanoseconds, because seconds as a decimal
  number are up to 1 ns off in a run of a year.
- **GL-6 Each command carries the identifier of its description.** The run
  refuses a command from the file of another scenario.
- **GL-7 One instance of Yamcs for each run.** In one instance, a second run
  writes over the first.
- **GL-8 The switch and the port belong to the run,** not to the scenario
  file. A file from another person never opens a port.
- **GL-9 Writers join through the plugin function of today.**
- **GL-10 The packets go out in the step,** without a second thread. The trial
  measured 23 µs (median) for 7 packets.

Phase 1 used no authorisation of the brief's section 4 in the app. The design
uses the ones for TLM-3, TLM-1 and FSX-5. TLM-2 stays.
