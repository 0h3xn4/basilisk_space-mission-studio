## Meshed parts of a moved group (MG-1, 2026-12-28)

- **MG-1 (one placement for model and mesh):** the thermal mesh
  places a part with `model3d.placements`, as the 3D model, the surfaces
  and the drawings do. Before, `thermal/mesh.py` used only the part's own
  position and rotation. It left out its groups and its joints.
  **Why:** the mesh must lie on the part that the user sees.
  **Found:** by reading the code while the detailed satellites were made.
  None of the 52 templates puts a meshed part in a moved group, so no
  golden file changes.
