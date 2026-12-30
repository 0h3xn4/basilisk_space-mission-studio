## 2026-12-30: cFS, from an empty scenario (CFS-74 to CFS-76)

The owner gave a new rule on this day. The user must be able to make each
feature and setting of an example or a template again in a new scenario.

- **CFS-74. A test makes template 56 again in the window.** It starts with
  **File › New scenario** and types into the forms. The result has the same
  values, bit for bit. The 3D model with its 154 parts, the mass, the
  inertia and the facets come from the satellite gallery (GAL-4).
- **CFS-75. A page that has nothing to edit yet says why.** The pages
  **NASA cFS**, **Ground link** and **Modules and modes** were grey in a new
  scenario. A line at the top now names what is missing, and only the fields
  below it are off (`WaitingBody` in `gui/firmware_editor.py`).
- **CFS-76. The satellite of template 56 is in the gallery.** It has the same
  body as that of template 07, so it is one more version of it, with the same
  picture. The block `cfs` stays out of a new spacecraft, as the packets of
  the ground link do (GAL-3): it belongs to the mission.
