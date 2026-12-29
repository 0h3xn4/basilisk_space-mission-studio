## The ground link, phase 1: trial and design (GL-1 to GL-20, 2026-12-29)

The owner's brief is `docs/ground-link/GROUND_LINK_BRIEF.md`. The design is
`docs/ground-link/GROUND_LINK_PLAN.md`, the measurements are in
`docs/developer/ground-link-trial/`. These are the choices of the design where
the brief says nothing:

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

**The owner's answers.** On 2026-12-29 the owner approved the design and the
recommendation of each question in the plan's section 14, in writing: "As per
your recommendations".

- **GL-11 An exception to NP-1 (Q1).** A live command reaches a flight software
  program through the Python bridge of today. C++ fixes the step and writes the
  record before Python sees the command, and the run waits for the bridge in
  each step. Only the lines that give on a command or an event of the program
  may join this path. They go when the bridge moves to C++.
- **GL-12 `bsk-sdk` 2.13.0 is a build tool (Q2).** It is in no package.
- **GL-13 Events go out live (Q3)** from a small C++ detector and from the
  program, with the time of their step. The final list stays the exact one.
- **GL-14 Another computer: not in the first version (Q4).**
- **GL-15 A writer for AIT, for telemetry only (Q5).**
- **GL-16 TCP is the default (Q6).** UDP cannot tell the sender what was lost.
- **GL-17 A person who does not know Yamcs does the how-to once before the
  release (Q7).**
- **GL-18 A block `ground_link` in the scenario file (Q8),** with a schema step
  and a migration. The switch and the port stay out of it.
- **GL-19 Commands to pointing modes: later (Q9),** because the mode switch is
  Python in the step.
- **GL-20 OpenC3 COSMOS is left out (Q10)** because of its licence.
