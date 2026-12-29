## Weather profiles from GNSS as a payload (PAY-18 to PAY-20, 2026-12-29)

- **PAY-18 (nominal slots, no almanac file):** the navigation satellites
  are in the slots that their operators publish, and drift from there.
  **Why:** a scenario stays one file that gives the same numbers on each
  computer, without a download. The number and the spread of the profiles do
  not depend on the exact phases. To predict single profiles, an almanac is
  needed. That is an open item in the backlog.
- **PAY-19 (the angle between the satellites tells the height):** a profile
  begins and ends at the angle that a bent ray needs, through one mean air.
  **Why:** a straight line would end each profile too early, because the
  bent ray reaches the ground when the satellite is more than 1 deg below
  it. Tracing each ray through real weather needs data that a design does
  not have.
- **PAY-20 (a list of events along a run):** a kind of payload can give
  places for a map, and its own rows for the CSV file. **Why:** a profile is
  an event with a place. A value for each time of the run would hide it.
