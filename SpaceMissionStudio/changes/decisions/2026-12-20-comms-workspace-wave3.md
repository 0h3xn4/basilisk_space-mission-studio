## Comms workspace, wave 3 (CW-1 to CW-4, 2026-12-20)

Slices C-2 and C-3 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.3 and §7),
approved by the owner on 2026-12-19. They use the kit parts of the
Orbit slices (ORB-7 to ORB-9) and the split model analyses (AW-8).

- **CW-1: Spacecraft radio and data borrows the form's Communications
  section with a picker of its own.** The Comms area has no header
  picker (its Overview's table picks for Edit radio and data). **Why:**
  the other pages (stations, links, link budget) are not per spacecraft.
- **CW-2: "the RF card for every RF link" is one table, Results › Link
  margins (`analyses/link_margins.py`), a row per link.** It reads the
  recorded series only: the station downlinks' `has_access`,
  `link_margin_db` and `link_closed`; the scenario links' `in_view`,
  `margin`, `link_closed`, `doppler` and `data_volume`. Without a
  recorded `link_closed`, closed means a margin of at least
  `link.required_margin_db`. Time in view uses the passes' midpoint rule.
  **Why:** a card per link does not scale to template 49's links and
  stations; a table sorts and copies. A link the run did not record still
  has its row, so no link is missing silently.
- **CW-3: the Timeline kinds are pass, downlink and obstruction.**
  **Why:** the events of the radio; eclipses go to Power and Orbit.
- **CW-4: Edit radio and data opens Comms › Spacecraft radio and data**,
  as ORB-10, AW-10 and PWR-10.
