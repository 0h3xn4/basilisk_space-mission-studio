### Added

- **Thermal and Software areas on the navigation rail** (thermal review
  R2, FSW review SW-10). The two areas share one design: a list of
  pages at the left, as in the Scenario area. **Thermal** (`Ctrl+8`)
  has **Thermal model**, a row per spacecraft with its model's state,
  nodes, conductors, radiative links, heaters and cases, and **Edit
  Thermal Model**. It also has **Analysis**, the thermal page with its
  tabs in the list. Run › Thermal and Results › Thermal stay, as the
  same page. **Software** (`Ctrl+9`) has **Projects**, the flight
  software export cards, and **SIL runs**. That page lists the SIL runs
  of this session, newest first, over the comparison of the run picked.
  Its **Prepare a SIL Run** chooses SIL and opens Run › Run.

### Changed

- **The flight software left Exports** (FSW review SW-10, FSW-UX-06,
  decision FIL-6). Exports › Flight Software is now Software › Projects,
  and a SIL run ends on Software › SIL runs. Exports › All exports names
  the new places of the flight software and SIL report exports, and
  opens them. Ctrl+1 to Ctrl+7 keep their areas.
- **The navigation rail no longer sets the window's least height with
  its names**: it shows its icons only when the names do not fit, so its
  least height is that of the icons. With the two new areas the names
  need about 590 px.
