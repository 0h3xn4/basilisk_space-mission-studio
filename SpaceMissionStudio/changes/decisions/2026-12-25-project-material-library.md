## Project material library and end-of-life optics (ML-01 to ML-07, 2026-12-25)

Thermal review R10 (backlog package P8). A thermal engineer keeps the
project's coatings and materials in one place, with the values at the
beginning and the end of life. The app had a built-in library and a
model's own materials, but nothing to share between scenarios and no
end-of-life optics.

- **ML-01 One JSON file per library.** It holds `format`
  ("SpaceMissionStudio material library"), `version` 1 and `materials`.
  Each material has the fields of a model's own material. The file is
  sorted by name and writes only the set fields, so two saves of the
  same materials give the same file. **Why:** the simplest format that
  a person can read and compare.
- **ML-02 The model keeps a copy.** Linking writes
  `model.material_library` (path and SHA-256) and copies the materials,
  each marked `library: true`. A run reads only the scenario, never the
  file. **Why:** a run stays reproducible from the scenario alone, and a
  missing file does not stop a run. The window says when the file and
  the copies differ.
- **ML-03 Linking replaces only the earlier copies.** The model's own
  materials stay. A link is refused, with nothing changed, in two cases.
  An own material has a library material's name, or the file no longer
  has a material that a part or a face uses.
- **ML-04 No built-in names in a library.** A library material cannot
  use the name of a built-in material. **Why:** a name then means one
  material everywhere.
- **ML-05 Linear degradation.** A material's absorptance and emissivity
  move linearly from the beginning-of-life values at age 0 to the
  end-of-life values at `eol_years`, and stay there after. **Why:**
  datasheets give the two values; a measured curve can be followed with
  cases at several ages.
- **ML-06 The mission age is `environment.age_years`.** It is thermal
  section version 10. A case override, a sweep or a goal seek changes it
  by its path, and so do a Monte Carlo dispersion and a parameter. It
  needs no new mechanism. Without it the optics are the beginning-of-life ones,
  and every existing file solves as before. The case notes say how far
  each material has moved.
- **ML-07 Additive model fields, no scenario schema step.** The link
  and the new material fields (`conductivity_w_m_k`,
  `solar_absorptance_eol`, `emissivity_eol`, `eol_years`, `library`) are
  written only when set, as for the groups (GR-1). Files without them
  stay byte-identical. 2.30 and earlier refuse a file with them as
  "unexpected field" and never read it wrongly.
- **ML-08 The record table is its own module.** The window edits its
  materials in the thermal editor's record table, and the editor opens
  the window. So `gui/record_table.py` now holds the table, and both
  import it from there. The editors add their heading tips to its
  `HEADING_TIPS`. **Why:** no import cycle (the import layers test), and
  the table needs nothing from the editor.
- **ML-09 The model editor edits the new fields too.** Its Materials tab
  has inputs for the conductivity and the end-of-life optics. The
  `library` mark is set only by the library window. **Why:** every field
  a page claims needs a widget (the field editability test), and an
  engineer may type the values for one model.
