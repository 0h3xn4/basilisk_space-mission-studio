## Orbit workspace (ORB-1 to ORB-5, 2026-12-19)

Slice O-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.4 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19.

- **ORB-1: the Overview computes no lifetime and no budget; it shows the
  latest estimate of Run › End of Life and of Budgets › Propellant
  (Compute budget) for a spacecraft while it is current, else "Not
  estimated" and "Not computed" with the page that makes it.** New
  read-outs `LifetimeWidget.current_lifetime(name)` and
  `BudgetWidget.current_delta_v(name)` give them; "current" is the
  pages' own staleness test (HF-02). **Why:** a lifetime or a budget
  takes up to minutes and depends on the choices on its page; a table
  must not freeze the window or show a figure made with choices nobody
  sees. A launch-delay sweep or an altitude trade leaves the Overview
  without a delta-V: the budget its table shows is not the nominal one.
- **ORB-2: a, e and i of a Cartesian state or a TLE are the osculating
  elements at the scenario epoch; the period is 2π √(a³/μ) with the
  central body's μ from Basilisk (a small body's from
  `engine.small_bodies`); a libration-point orbit shows its name and its
  three-body period, without elements.** **Why:** the same state the run
  starts from; a halo orbit has no Keplerian elements about one body.
- **ORB-3: the table fills while the Overview shows, not on every edit
  made elsewhere.** **Why:** the TLE propagation and a new halo
  orbit's correction cost time; nobody sees the table meanwhile.
- **ORB-4: the generator buttons press the Scenario area's own buttons;
  their dialogs open over the Orbit area, which stays shown.** The
  phasing and ROE buttons are off, with the reason, while the scenario
  has no spacecraft (a formation follows one). **Why:** one code path
  for the three generators (Undo, the toast, the value marks); the
  Tools › Scenario commands still go to Scenario › Spacecraft as before.
- **ORB-5: the area is built by `orbit_workspace.install_orbit_area`,
  called once at the end of `MainWindow._fill_areas`, and the
  breadcrumbs show the list path of any area whose content is a
  `Workspace`.** Its links hold the window weakly. **Why:** wave 2 adds
  five workspaces in parallel; a short hook in `main_window.py` keeps
  their changes apart, and a closure over the window would keep a
  dropped window alive (`test_menu_bar`).
