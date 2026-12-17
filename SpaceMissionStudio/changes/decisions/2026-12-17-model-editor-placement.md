## 3D model editor: placement helpers (2026-12-17)

Model editor review 2026-12, slice S5 (finding ME-06). New `model3d/placement.py` and `gui/model_placement.py`.

| ID | Decision | Rationale |
|---|---|---|
| PL-1 | Every helper writes only `position_b_m` and `rotation_deg`; nothing about how a part was placed is stored. | No file-format change; the result is what a user could type, and the review said "placement helpers that write the same two fields". |
| PL-2 | Faces are the six faces of a part's bounding box in its own frame (`+x` ... `-z`), for shapes and mesh parts alike. | One rule for every part; a mesh's own faces change with the mesh. |
| PL-3 | "Place against" turns the part by the smallest rotation that makes its face look opposite to the target face, then moves it so the face centres meet (or, "keep", only along the normal), plus the gap along the target's outward normal. | Predictable: a part already facing the right way does not turn. |
| PL-4 | Euler angles come back from the matrix as `R = Rz(yaw) Ry(pitch) Rx(roll)`, rounded to 1e-9 deg; quarter turns are snapped to exact matrices first, so 90 is stored as 90. At pitch +/-90 deg roll is 0. | No 89.99999999999999 in a saved file. |
| PL-5 | A mirror copy is placed with `M R L_y` (M the body reflection, L_y the part's own y reflection): every shape is symmetric about its own x-z plane, so this is the exact mirror image with a proper rotation. A mesh part also gets its y scale negated, which mirrors any mesh exactly (the winding is reversed by the existing negative-scale rule). A box's `+y` and `-y` face settings swap; face properties are copied. | No new "mirrored" flag in the format; works for any rotation and any mesh. |
| PL-6 | The mirror copy's name swaps `+plane` and `-plane` ("panel +y" becomes "panel -y"), else gets " mirror"; its `source_id` is cleared and it gets no stowed pose or equipment. | The usual naming of twin parts; a re-import does not match a user's copy. |
| PL-7 | Turn shortcuts Ctrl+[ and Ctrl+] (window-wide in the editor), shown in the buttons' tooltips. | Design rule 5; they were free in the editor. |
