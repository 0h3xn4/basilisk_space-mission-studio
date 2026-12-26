## Telemetry packets from a SIL run (SW-21, 2026-12-26)

- **TLM-1 The packets are those of the export's XTCE file.** One
  definition then serves the file and the link, and a ground tool needs
  nothing else.
- **TLM-2 This computer only.** The packets go to 127.0.0.1, so the rule
  that only downloads leave the computer still holds. A relay can send
  them on.
- **TLM-3 Out only.** Commands from ground software would make a run
  depend on when they come. Timed commands of the scenario (SW-19) keep a
  run repeatable.
- **TLM-4 One set per simulated second by default.** A run without a pace
  has thousands of steps per second, more than a display shows or a UDP
  buffer holds. 0 sends each step.
- **TLM-5 A lost packet never stops the run.** The run counts packets that
  it could not send, and its results do not depend on them.
- **TLM-6 The next port for each other spacecraft.** Their packets have
  the same identifiers, so only the port tells them apart.
- **TLM-7 A Monte Carlo batch sends none.** Its cases run side by side, so
  their packets would mix.
