## Passing a payload on to the run (PAY-7 to PAY-9, 2026-12-29)

- **PAY-7 (by a command of the user, into parts that exist):** **Pass on**
  writes an ordinary instrument, an ordinary heat source and the ordinary
  detector of the planner. Nothing goes on by itself. **Why:** a payload
  that changed a run would change results without a step of the user. The
  engine needs no new model, and the user can see, edit and remove the
  parts where they always are.
- **PAY-8 (the mean of an orbit, or the values at work with a plan):** an
  instrument of a run works all the time, so it gets the mean. When an
  activity of the operations plan switches it, it gets the values at work.
  **Why:** the data and the energy of an orbit are then right in both
  cases.
- **PAY-9 (tied by the name, and compared):** the instrument and the heat
  source have the name of the payload. A check, `payloads.other_values`,
  warns when their values differ by more than 0.5 %. **Why:** old values in
  a run are easy to miss. The detector of the planner has no name, so the
  page shows the difference and no check warns.
