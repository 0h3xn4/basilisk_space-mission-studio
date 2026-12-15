### Added

- **The thermal model editor shows the values the solver uses**
  (thermal review TH-06). The tables have read-only columns **C used**
  (nodes), **G used** (conductors), **α used** and **ε used** (faces),
  computed as the solver computes them, with their source on hover. A
  value that cannot be computed shows "—" and why. The **Conductance**
  button is gone: **G used** shows every conductor's value.

- **Structured inputs in the thermal model editor** (TH-07). A
  conductor shows only the inputs of its kind, in a form under the
  table. A range is two numbers (lowest, highest). cp(T) and k(T) are
  tables with a plot, under their table. A case's overrides are rows
  with a parameter picker, the value and the model's value; a wrong
  value or path is refused at its row. The scenario file does not change.
