## VAL-7 and VAL-8: the order of a quaternion, and the Sun sensors' cones (2026-12-29)

- **VAL-7: quaternions are shown as Markley and Crassidis write them.**
  The owner, 2026-12-29: "For the quaternions please use the convention
  from markley and crassidis".
  - **The convention.** `q = (v, q4)`, the vector part first and the
    scalar part last; `A(q) = (q4² − |v|²) I + 2 v vᵀ − 2 q4 [v×]` from
    the reference to the body; `A(p ⊗ q) = A(p) A(q)`. Checked in F. L.
    Markley, *Attitude Representations for Kalman Filtering*, AAS 01-309,
    2001, equations 1, 3, 9 and 10. The book of 2014 was not available in
    full for the check.
  - **Only the order changes.** Basilisk's quaternion is of the same turn
    [BN] with the same signs, so (q1, q2, q3, q4) = (β1, β2, β3, β0). A
    C++ test compares the matrix of the formula with the attitude.
  - **Where.** The 3D view's sheet and Copy values, the plots and their
    readout, Compare, Results › Output, and the calculation of a sample.
    The recorded columns stay q0 to q3 and the view reorders them
    (`SeriesDisplay.order`). The scalar part has the label "q4 (scalar)",
    because q1 to q3 are in both conventions.
  - **What keeps its order** (a change needs the owner's approval): the
    star tracker's series, its CSV file and the saved runs (scalar first);
    the firmware interface and its bench report (scalar first, the report
    says so); CCSDS AEM (`Q1 Q2 Q3 QC`) and glTF (`x, y, z, w`), scalar
    last by their standards; MuJoCo's `quat` (scalar first).
  - 2.36.0 was published with the scalar part first in the 3D view.
- **VAL-8: the Sun sensors' cones have a switch of their own, off at
  first.** The owner, 2026-12-29: "Yes, hide them by default". Six coarse
  Sun sensors with fields of view of 110 degrees cover the spacecraft. An
  own switch, because the app remembers "Fields of view and plumes" as
  each user has set it: another default there would reach nobody who used
  the view before. The two switches are independent. The equipment's kind
  says which cones these are (coarse and fine Sun sensors).
