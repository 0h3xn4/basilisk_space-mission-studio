## Lifetime against altitude (template recreatability TR-04, 2026-12-18)

| ID | Decision | Rationale |
|---|---|---|
| LS-1 | The sweep is a group of the End of Life page (**Lifetime against altitude**), under the estimate's inputs, and not a general parameter sweep of any field | It is the sweep the example and the audit name; the page already holds the inputs (solar activity, drag coefficient, look ahead) that the sweep takes. A general sweep needs a design of its own |
| LS-2 | Each altitude starts from the scenario's start, with no deorbit burn and the scenario's propellant (End of last run, Lower perigee to and Set to are not used) | The example's natural lifetime; a run's final state belongs to one altitude only |
| LS-3 | The altitude is the semi-major axis less `constants.EARTH_EQUATORIAL_RADIUS_M`; the eccentricity and the other elements stay | The radius every other altitude in the app uses (the altitude trade, the decay plot) |
| LS-4 | Keep Sun-synchronous is ticked when the orbit is within 0.05 deg of its Sun-synchronous inclination, as the altitude trade decides; the user can change it | The altitude trade's rule, now visible and changeable |
| LS-5 | Altitudes are typed as a comma list in km; empty gives five around the spacecraft's own, 50 km apart (`propellant_budget.default_altitudes_km`); at most 50 | The altitude trade's field and default, so the two sweeps read the same; at about 6 s each, 50 is about five minutes |
| LS-6 | The altitudes run one after the other in one worker thread, with progress and Cancel; an altitude that fails keeps its reason in the notes and the sweep goes on | A few seconds each; a process pool (as the altitude trade has) is not needed for that |
| LS-7 | `examples/altitude_lifetime_sweep.py` calls `engine.lifetime_sweep`. Its numbers move by 0.01 to 0.02 years (the radius of LS-3 in place of 6378 km); `docs/changes.md` records it | The owner asked that every example be recreatable in the app: the same code gives the same numbers. The app's own results do not change; the golden files are byte-identical |
| LS-8 | A stale sweep reads "not current" in its rule columns, with the stale banner, as the estimate does | Audit 2026-12 HF-02 |
