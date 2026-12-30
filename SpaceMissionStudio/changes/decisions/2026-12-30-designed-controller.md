## A user's own attitude controller, without code (2026-12-30)

The second of the three steps that the owner approved on 2026-12-30: choose,
design, program. The approval covers the optional addition to the scenario
file.

- **CTL-7: the user's own controller is a module in C, filled from a
  table.** The table is `design` of the chain module `designedController`
  (schema 48). One law serves gains per axis, a gain matrix and a state
  space, with filters, a deadband and limits. A formula or a block diagram
  would need an interpreter in each step, and no Python may run there
  (decision NP-1).
- The module has the form of one of Basilisk's C modules.
  Therefore the flight software export, its replay and the software in the
  loop take the same file as the run. It is built outside Basilisk with
  Basilisk's own `bsk-sdk`, as the ground link is (GL-28), and comes with the
  installers. An install from source refuses a run with it and says what to
  build. For the same reason no template uses it.
- The law acts on the rotation vector, not on the MRP. A gain is then a
  torque for an angle, in N·m/rad, as design tools give it.
- An axis at its largest torque does not add to its integral. A torque that
  is not a number stops the run with the reason.
- The page **Software › Modules and modes** shows the module and keeps its
  table. The table is edited in one place only, on the **Attitude** page.
- **CTL-8: the margins of a design are calculated, not only measured.** The
  form needs an answer while the user types, and a measurement takes many
  runs. So the form and **Control margins** calculate the sampled linear
  loop: its poles, its frequency response and its release from an angle. What
  is left out is said beside the numbers. The measurement on the whole
  simulation stays. The spread over an uncertain inertia uses the calculated
  loop with a fixed seed, so the same scenario gives the same numbers.
