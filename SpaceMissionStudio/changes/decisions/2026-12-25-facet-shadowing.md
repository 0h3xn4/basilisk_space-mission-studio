## Facet shadowing (FS-1 to FS-9, 2026-12-25)

Burki asked for every idea of the 42 review ("All of them", 2026-12-18,
and 2026-12-20: no idle or future-work items). This is I42-16 of the
environment group. Only the idea comes from 42; no 42 code was used.

- **FS-1 A module of the app's own.** Basilisk's facet drag and facet
  solar pressure effectors take each facet's area once, when it is added,
  and the solar one keeps its geometry private. Neither can shade a facet
  during a run. `engine/facet_shadowing.py` computes the same force and
  torque and writes them into an `extForceTorque` effector. A scenario
  without the switch builds Basilisk's effectors as before.
- **FS-2 Schema step 21.** `SpacecraftConfig.facet_shadowing` is a field
  a version 21 reader refuses, so the file version steps;
  `_migrate_21_to_22` only sets the version. It is written only when set.
  It needs facets, a 3D model, and drag or solar pressure.
- **FS-3 A table made before the run.** Rays from 64 points on each facet
  go toward 400 directions spread evenly over the sphere (a Fibonacci
  lattice). This takes 0.3 s for template 23 and 0.4 s for template 28.
  During the run, the lit part for a direction is the mean of the three
  nearest directions', weighted by the inverse of their angle.
- **FS-4 One table for the light and the flow.** Both are parallel rays.
  The flow's thermal spread, which also reaches faces the bulk flow
  misses, is left out.
- **FS-5 Basilisk's equations.** The pressure and the drag on each facet
  are those of Basilisk's facet effectors, with the area times its lit
  part. The eclipse factor scales the pressure as in Basilisk. The
  solar flux is the 1368 W/m^2 that Basilisk's facet effector is
  compiled with in bsk 2.12.0, measured by a test. Its Python constants
  and the C header in this repository say 1361 W/m^2.
- **FS-6 The force is held over a step.** The module runs once in each
  dynamics step, from the state at its start. Basilisk's effectors run in
  every integrator stage. Template 07 with only its bus has nothing to
  shade. There, over 600 s, the pressure matches Basilisk's to 1e-6 and
  the drag to 0.1 %, each against Basilisk's value of the step before.
- **FS-7 Facets match faces by name.** A facet named `part: face`, as the
  model's facets are, is shaded by the other parts. A facet with another
  name is never shaded, and the run warns
  (`run.facet_shadowing_unmatched`).
- **FS-8 The deployed model.** The table is made for the model in its
  deployed state. Moving parts stay put, as Basilisk's fixed facets do.
- **FS-9 What the results show.** `<sc>.facet_shadowing.sun_shaded_fraction`
  and `.flow_shaded_fraction`: the part of the area turned toward the Sun
  or the flow that other parts shade. The disturbance-torque analysis
  reads the module's force as it reads Basilisk's. Monte Carlo still
  refuses to disperse the coefficients of facets.
