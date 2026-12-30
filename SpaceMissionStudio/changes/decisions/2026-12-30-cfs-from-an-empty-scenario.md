## 2026-12-30: cFS, from an empty scenario (CFS-74, CFS-75)

The owner gave a new rule on this day. The user must be able to make each
feature and setting of an example or a template again in a new scenario.

- **CFS-74. A test makes template 56 again in the window.** It starts with
  **File › New scenario** and types into the forms. The result has the same
  values, bit for bit. The test leaves out the 3D model with the mass, the
  inertia and the facets that it gives. Its 154 parts have the same form,
  which another test proves.
- **CFS-75. A page that has nothing to edit yet says why.** The pages
  **NASA cFS**, **Ground link** and **Modules and modes** were grey in a new
  scenario. A line at the top now names what is missing, and only the fields
  below it are off (`WaitingBody` in `gui/firmware_editor.py`).
