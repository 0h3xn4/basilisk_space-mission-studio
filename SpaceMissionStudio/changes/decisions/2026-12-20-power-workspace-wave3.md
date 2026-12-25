## Power workspace, wave 3 (PWR-7 to PWR-10, 2026-12-20)

Slices P-2, P-3 and P-4 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.2 and §7),
approved by the owner on 2026-12-19. They use the kit parts of the
Orbit slices (ORB-7 to ORB-9) and the split model analyses (AW-8).

- **PWR-7: Power system borrows the form's Power section with the
  area's own header picker** (`BorrowedSectionPage(picker=...)`), so one
  Spacecraft list drives every page but the Overview. **Why:** the area
  already had a header picker (P-1); a second one on the page could
  disagree with it.
- **PWR-8: the energy balance is a read-out of recorded series
  (`analyses/energy_balance.py`).** Generation = recorded
  `battery_net_power` + `power.bus_idle_power_w`; orbits are whole
  osculating periods from the start (`orbit_workspace.orbit_period_s`),
  a mean over them, one row for a run shorter than an orbit. A comms
  pointing load is not recorded apart, so it stays in the net power; a
  note says so. **Why:** the review asks for no new computation in the
  run (WK-03, §5.2).
- **PWR-9: the findings are the battery losing energy over the whole
  orbits, a generation below the budget's duty-cycle average with
  margins or below a system mode's need, and a simulated load more than
  10 % (`LOAD_TOLERANCE`) from the budget's duty-cycle average load.**
  **Why:** these are the three ways the run and the budget can tell
  different stories about the same spacecraft (the template 26 example of
  WK-03: 60 W simulated, 50.70 W budgeted).
- **PWR-10: Edit power system opens Power › Power system**, as ORB-10
  and AW-10.
