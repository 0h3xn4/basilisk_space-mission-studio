## The thermal editor shows what the solver uses (thermal review slice R4: TH-06, TH-07, 2026-12-15)

The December 2026 thermal review (`reviews/thermal-2026-12.md`) found that
the thermal model editor hid the values the solver uses (C, mass and cp
blank on generated nodes; a conductance only on a button; face optics only
as a coating name, TH-06), and that structured data was typed as text
(ranges "low, high", cp(T), k(T) and case overrides as JSON, a conductor
table of 12 columns, TH-07). Burki chose wave 1 of the review on
2026-12-15 (R1, R2a+R3, R4). This slice is R4. No file format and no
computed temperature changes: the editor writes the same JSON.

- **TE-1. Computed columns are read-only columns of the same tables
  ("C used [J/K]", "G used [W/K]", "α used", "ε used"), grey, with the
  source on hover; a value that cannot be computed shows "—" and why.**
  **Why:** the review's proposed fix; beside the inputs, the engineer sees
  input and result on one row. A column kind "c" that `records()` skips
  keeps the round trip exact.
- **TE-2. The values come from `thermal.network`: `build` now calls two
  new functions, `node_capacitance` and `facet_optics`, which the editor
  calls too.** **Why:** one code path, so the editor cannot drift from
  the solver. The move is exact (same operations, same order); the golden
  files and the thermal V&V tests are unchanged.
- **TE-3. A cp(T) node shows C at 20 °C and a k(T) conductor shows G at
  the table's first temperature, as `network.build` reports them; the
  hover says that the solve reads the table at the node temperatures.**
  **Why:** no temperature is known before a solve.
- **TE-4. The columns are computed 150 ms after the last edit and when
  the group shows, on the GUI thread; the model's thermal geometry is
  cached (four models).** **Why:** about 10 ms for template 32 after the
  first build (27 ms), below the 50 ms rule; a worker is not needed.
- **TE-5. A conductor's kind-specific inputs move from the table to a
  form under it, which shows the selected conductor's kind only; the
  table keeps name, nodes, kind and G used.** The columns stay in the
  table model, hidden, so the record and the tests reach them as before.
  The **Conductance** button and its label are gone: G used shows the same
  value and how for every row. **Why:** the review's "form per conductor
  kind"; 12 columns, most of them empty, made the wrong column easy to
  fill.
- **TE-6. A range cell is edited with two number fields (lowest,
  highest) and, for an optional range, a box for none. A highest below
  the lowest is marked out of range, never changed (HF-04).** **Why:**
  the review's range picker; a swapped range was a likely error.
- **TE-7. cp(T), k(T) and a case's overrides are edited under their
  table, not in a dialog** (CLAUDE.md: modal dialogs only for destructive
  confirmations and wizards). Each valid change is written to the cell at
  once; until the editor's content is valid it says what is wrong and the
  cell keeps its last valid value. A JSON cell no longer opens a line of
  JSON: a double-click or F2 opens its editor. **Why:** no OK button to
  forget, and no invalid JSON in the model.
- **TE-8. The case editor lists the parameters a case can change (the
  environment, then each record's fields by kind; a conductor's of its
  kind) by the Studies picker's labels, with "Other parameter, by its
  path"; a value is read by the field's type, and `thermal.cases.apply`
  checks the set.** **Why:** the review's parameter picker; a misspelt
  path or a wrong type is refused at its row, not as a validation error
  at Solve. The JSON page still takes any override.
- **TE-9. Not in this slice:** picking faces in the 3D view (the model
  editor review's S4 builds the picker; thermal reuses it later); the
  form's view of the spacecraft has no flexible solar arrays, so an array
  node's C shows "—" in the editor until R2a passes the arrays (the solve
  is not affected).
