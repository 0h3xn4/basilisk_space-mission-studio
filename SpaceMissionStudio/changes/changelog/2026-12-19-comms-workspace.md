### Added

- **A Comms area on the navigation rail (Ctrl+Shift+5)** (workspaces
  review 2026-12, slice C-1, WK-04). It holds the communications work in
  one place, between Budgets and Thermal. Its **Overview** shows the
  network (ground stations, and links by kind) and a row for each
  spacecraft: its radio (Downlink and data, Downlink, Data with no
  downlink, Links only or No radio), the downlink frequency, rate and
  transmit power, the data its instruments make, its storage and its
  links. **Edit radio and data** opens the spacecraft's RF link in its
  form. **Ground stations** and **Links** are the Scenario area's own
  pages, shown here, so an edit is an edit of the scenario (Undo, the
  Problems panel). **Link budget** is the downlink budget at a geometry.

### Changed

- **Tools › Link budget at a geometry... opens Comms › Link budget**, a
  page of the Comms area, not a window of its own. Results › Dashboard's
  **What if...** opens the same page. The figures and Show calculation
  are as before; an input's source in the calculation now reads
  "option: Comms › Link budget, Range".

### Fixed

- **The link budget no longer sends you to an empty Dashboard** (WK-05).
  Its text said that a run's link margin is on Results › Dashboard, which
  shows only a spacecraft with Comms pointing. It now points to
  Results › Plots, group Link.
