## Optical properties per face for meshes (OP-1 to OP-5, 2026-12-25)

Model editor review 2026-12, slice S14, backlog package P9. Builds on the
project material library and its end-of-life optics (thermal review R10,
ML-01 to ML-09).

- **OP-1 A mesh's faces are grouped by the axis they face.** Each plane
  of an imported mesh falls in the group of the part-frame axis its normal
  points along most ("+x" to "-z"; a tie goes to x, then y). The groups
  stay when the mesh file changes, unlike the plane names (D-02), and they
  are the names a box already has. Face properties and excluded faces take
  them, and thermal's face entries and model materials reach them.
- **OP-2 Facet names stay.** Only a mesh face's group changes (from
  "mesh" to its direction); the facet names ("<part>: plane k"), areas,
  normals and coefficients stay, so no stored facet and no result moves
  until a user sets a property for a direction.
- **OP-3 Two sides through the geometry, not a flag.** A panel already has
  "+z" and "-z", and a thin closed mesh's two sides fall in opposite
  groups, so each side takes its own properties. An open, single-layer
  mesh keeps facets on its wound side only: doubling them would change the
  facets and thermal's ray casting for every such mesh. Left for later
  with a user need.
- **OP-4 One optics source shared with thermal: the face's material.** A
  face's material (else its part's) is what thermal reads for absorptance
  and emissivity, including the end-of-life values and years of R10. The
  editor shows both ends in the per-face table rather than adding a second
  set of optics to the face. Drag and reflection coefficients stay as
  typed: the app does not age them.
- **OP-5 No schema step.** The new face names are values, which an older
  app refuses with "not a face of" rather than misreading, as for the
  additive group fields (GR-1). Existing files and templates are unchanged.
