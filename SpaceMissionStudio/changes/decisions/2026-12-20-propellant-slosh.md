## Propellant slosh (SL-1 to SL-6, 2026-12-20)

Burki asked for every idea of the 42 review ("All of them", 2026-12-18,
and 2026-12-20: no idle or future-work items). This is the slosh group:
I42-10. 42 is NOSA 1.3: its idea is used, none of its code. The models
are the usual equivalent mechanical ones (Abramson, NASA SP-106; Dodge
2000).

- **SL-1 Schema step 19.** The spacecraft list `slosh` is a field a
  version 18 reader refuses, so the file version steps;
  `_migrate_18_to_19` only sets the version. The list is written only
  when it has a mode.
- **SL-2 Basilisk's own state effectors, unchanged.** `spring_mass`
  builds `linearSpringMassDamper` and `pendulum` builds
  `sphericalPendulum`. Both are in Basilisk 2.12 and tested there.
- **SL-3 The slosh mass is part of `dry_mass_kg`**, as for the flexible
  arrays. The hub gets the rest. The flight software's inertia counts
  each mass at its rest point. A scenario's total mass does not change
  when a mode is added.
- **SL-4 A spring-mass mode is given by its frequency and damping
  ratio**, with the hub held. A tank's slosh analysis gives these
  numbers, not a stiffness. SMS works out k = m (2 pi f)^2 and c = 2 zeta m (2 pi f).
- **SL-5 Slosh needs full-attitude dynamics and an adaptive integrator**,
  as the flexible arrays do. `orbit_only` and fixed-step integrators are
  refused with a message that names the fix.
- **SL-6 An SMS logger reads each mode's state** from the spacecraft's
  dynamics manager at the record interval, since the two effectors write
  no output message. Its lineage is `sms_module`. No template uses slosh
  yet; one can come with a thrusting example.
