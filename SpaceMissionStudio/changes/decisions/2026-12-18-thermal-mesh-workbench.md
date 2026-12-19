## Thermal mesh workbench (MW-01 to MW-05, 2026-12-18)

Thermal coherence review slice S3 (TC-03, TC-04). The owner chose "All
four, triangles opt-in" on 2026-12-18, which approves the format change.

- **Decision MW-01: thermal section version 6, opt-in; the Generate
  dialog's choices are kept as the section's `generation`.** Version 6
  adds `mesh.element_type`, `mesh.face_sizes_m` and `generation`; each is
  written only when used (`element_type` "quad" and empty face sizes are
  not written), so a version 5 model saves byte for byte as before and
  the templates stay byte-identical. **Keep these choices for the next
  Generate** is on by default, so Generate again starts from the user's
  choices (TC-03's likely error: losing them). Its tooltip says that the
  file then needs version 6. A kept choice for a part no longer in the 3D
  model is passed over and named in the dialog, not refused, so deleting
  a part never makes a scenario invalid. A part's node named as the
  part's own is kept as "" (the default). Generate again keeps the face
  sizes of a node that keeps its name, on its parts. **Why:** the
  simplest form that remembers the choices; opt-in keeps older files
  and results as they are.
- **Decision MW-02: triangles split each element from its first corner;
  a sphere's and an imported mesh's triangles are cut into n x n
  triangles, n = ceil(longest edge / size).** Each skin keeps its face
  name, so face entries, coatings and materials apply as before. A
  triangle cut from a curved face takes its own normal, wound like the
  face's outward normal. With quadrilaterals an imported mesh stays one
  element per face (its note now says triangles cut it to size), so no
  version 5 result changes. A node in triangles has about twice the
  elements at the same size and slightly different temperatures (a test
  holds them within a quarter of the spread of the quadrilaterals' on a
  box heated on one side). **Why:** uniform subdivision keeps the
  elements of one face corner to corner; a mesher (Delaunay, advancing
  front) is a dependency and a larger change (S5 later).
- **Decision MW-03: `face_sizes_m` keys are "part:face" (a face or a face
  group such as "sides") or "part"; elements of faces cut to different
  sizes are joined along the length their edges share.** A face takes its
  own size, else its group's, else the part's, else the node's. A panel
  and a flexible array take the finer of their two sides (their elements
  have both). `meshed.sizes_of` gives a plain size for a version 5 mesh
  and a `thermal.mesh.Cut` otherwise; `edges` runs the shared-length pass
  only for the parts in `MeshModel.irregular` (face sizes or triangles),
  so a version 5 model is cut and joined bit for bit as before. **Why:**
  without the pass, a finer face would be cut off from its neighbours
  (their edges no longer meet corner to corner).
- **Decision MW-04: the Mesh tab is the second tab, after Nodes, and
  edits the Nodes table's cells.** Its node table mirrors the Nodes
  table's mesh cells (one model, two views), so the section has one
  source. The face sizes are a hidden, read-only Nodes column of a new
  kind "H" (JSON edited elsewhere), edited in the Mesh tab's own table.
  The first meshed node is selected when the tab fills, so its face sizes
  show at once. A problem on `nodes[...].mesh...` opens the Mesh tab on
  that node. **Why:** the 3D view is a `QWebEngineView`, made when the
  tab is first shown (CLAUDE.md rule 6); as the first tab it would be
  made each time the thermal page opens.
- **Decision MW-05: an element's size is its longest edge, its aspect
  ratio the longest over the shortest edge.** The table shows the
  smallest and largest element and the worst aspect per node. **Why:**
  the longest edge is what the element size bounds; the edge ratio is the
  simplest measure that is 1 for a square and grows for slivers.
