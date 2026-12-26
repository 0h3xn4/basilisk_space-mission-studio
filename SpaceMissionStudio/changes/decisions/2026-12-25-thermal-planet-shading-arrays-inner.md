## Planet shading, traced arrays and inner exchange (RT-01 to RT-04, 2026-12-25)

Thermal review R8, the rest (backlog package P8). Shading and exchange
covered only the Sun and the outer faces. A thermal engineer also needs
the planet's albedo and infrared shaded, the arrays in the scene, and
the radiation inside the bus.

- **RT-01 Planet shading by rays over the disc.** Rays leave sample
  points on each face toward 16 directions spread evenly over the
  planet's disc. Each is weighted by its cosine on the face. The share
  that meets no part multiplies the face's albedo and infrared. Nadir
  directions within 2° share one cast. **Why:** the disc of low orbits
  is wide (about 130°), so one ray to nadir would be wrong.
- **RT-02 Arrays at their initial deflection.** With `arrays`, each
  flexible array without a drive is a 2 mm panel at its hinge. Its
  cells face `+z` and its back `-z` in the scene. A Sun-tracking array
  stays out, because it turns during the pass. **Why:** a fixed array is
  where it is for the whole pass, and its flex is millimetres.
- **RT-03 Opt-in in version 11.** `planet_shading`, `arrays` and
  `inner_emissivity` are written only when set. Existing models and
  templates stay byte-identical. `arrays` alone traces nothing.
  **Why:** they change the results, so a model asks for them (TW-01).
- **RT-04 Inner exchange as one wall per holder.** Each part inside
  another (`geometry.enclosures`) sees only the holder's inner wall.
  The wall has the holder's area and `inner_emissivity`. The radiosity
  star is solved exactly into a link between every two of its nodes,
  the wall's spread over the holder's faces by area. A part takes its
  material's emissivity, else the wall's. **Why:** the model has no
  inner surfaces to trace, and the small body in an enclosure is the
  textbook case.
