### Added

- **Real-time pacing for SIL runs (idea I42-23).** `sil --pace FACTOR`,
  and Pace on the SIL form, hold each step to the host's clock. 1 is
  real time and 2 twice as fast. A program that cannot keep up falls
  behind but skips no step. The summary and the report's `pacing` say
  how many steps were late and by how much. Without a pace, a run goes
  as fast as the program answers, as before.
