## SIL real-time pacing (idea I42-23)

- **SP-1 The pace holds each step to the host's clock, from the first
  step on.** A step waits until its simulation time, divided by the
  factor, has passed since the first step. **Why:** waiting against a
  fixed origin does not drift, as a wait per step would.
- **SP-2 A late step is counted, not skipped.** A step more than 1 ms
  after its time counts as late, and the largest lag is kept. **Why:**
  the comparison needs every step. Skipping would change the answers.
- **SP-3 The pace changes only the timing.** The answers and residuals
  are those of the run without it. **Why:** the program gets the same
  frames; only the time between them changes.
- **SP-4 The form remembers the pace like the deadline.** **Why:** it is
  a choice of how this spacecraft's program is tested (slice SW-09).
- **SP-5 No other time source for now.** 42's external and NOS3 time
  modes wait for a hardware-in-the-loop phase. **Why:** the programs run
  on the host, so its clock is the only one there is.
