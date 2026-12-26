### Added

- **Optical properties per face for imported meshes** (model editor
  review 2026-12, slice S14). A mesh part's faces are grouped by the
  part axis they face, **+x** to **-z**, so you can clear them, give them
  a material and reflection coefficients, and have thermal take that
  material, as for a box. The part form's per-face table shows the
  absorptance and emissivity of each face's material at the beginning and
  the end of life (from the project material library's end-of-life
  optics). Nothing changes for a model that sets none of this.
