## The command of the torque rods without an iteration (ROD-1 to ROD-6, 2027-01-02)

Decision CI-12 found that the rod command of template 51 differs between
computers, and called the field-rod system ill-conditioned. It is not: for
three rods along the body axes its two singular values are equal. The
third is zero, because no rod can make a torque about the field.

The cause is the solver. `svdcmp` in Basilisk's `mtbMomentumManagement` stops after
30 iterations without a result about once in 10,000 to 30,000 steps. In
120,000 random fields it gave 8 wrong commands, wrong by 10 % to 100 %. The
last bits of the field decide which step it is.

- **Decision ROD-1: the app has its own module, `rodMomentumManagement`.**
  It has the law, the messages and the names of Basilisk's module (Hogan
  and Schaub, 2015). Only the calculation of the dipoles is new: two
  equations across the field, made perpendicular with one Jacobi rotation.
  It gives the smallest dipoles whose torque is nearest to the wanted one,
  in a fixed number of operations. The limit for a field that is too small
  (1e-11 T) is the same.
  - Not taken: a regularized solve, as the backlog proposed. It changes the
    command of every step. The exact answer needs no regularization.
  - Not taken: Basilisk's `mtbMomentumManagementSimple` with its modules.
    They do not know target speeds for the wheels.
  - Not taken: a change of the fork's `svd.c`. The app runs on the
    published Basilisk, and Basilisk stays as it is.
- **Decision ROD-2: one module, in C and in Python, with the same bits.**
  The C module is in `fsw_export/app_modules`, as `designedController`. The
  installers run it (`cpp/controller`), and the flight software export
  writes it into its projects. Thus no Python works in the steps there
  (NP-1).
  - An install from source has no extension and runs the same operations in
    Python. It is not refused, as a user's controller is: thirteen
    templates use the module, and they must run there.
  - `cpp/tests/test_native_rod_momentum.py` compares the
    two bit for bit.
- **Decision ROD-3: the tag stays `<spacecraft>_mtbMomentumManagement`.**
  Value overrides, probes and seeds of older scenarios name it. There is no
  schema step.
- **Decision ROD-4: a run exported as a Python script uses the app's
  module** (`rod_momentum.module()`), so the script gives the results of
  the run.
- **Decision ROD-5: the wider tolerances of the baselines go.** Templates
  21, 23, 26, 27, 33, 34, 48, 51 and 55 had them for this solver. We
  changed the start by 3e-14 and 5e-14 of itself. Before, the rod command
  of template 23 moved by 1.38 of its scale, and that of template 51 by
  0.71. Now no rod command or wheel speed of these templates moves by more than
  1e-7.
- **Decision ROD-6: the credit and its limits.** The source files have
  Basilisk's notice (ISC) and say that they are changed and that Basilisk's
  authors did not review them. `docs/sources.md`, the model page and the
  licence list name the source. The archive of Basilisk's sources for the
  export does not have `mtbMomentumManagement` and `svd` any more.
