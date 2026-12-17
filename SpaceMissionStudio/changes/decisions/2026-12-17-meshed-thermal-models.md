## Meshed thermal models and the banded temperature map (TM-01 to TM-08, 2026-12-17)

The owner asked why the thermal results do not look like a
finite-element thermal tool's (a meshed spacecraft, one colour per
element, a banded legend) and said the lumped model is not enough, and
that Generate from the 3D model must mesh too. The owner picked "Mesh
templates 33, 34 and 48" on the thread's decision card (2026-12-17
08:43Z): those three templates change results, every other template
keeps its numbers byte for byte.

- **TM-01 A node may carry a `mesh`; elements are not stored.**
  `mesh` holds `element_size_m`, and optionally `thickness_m` and
  `conductivity_w_m_k`; a node without it is lumped as before. The
  elements are cut again from the 3D model at every solve. Section
  version 5, written only when a node has a mesh (TW-01's rule).
  Rationale: a stored mesh goes stale with every model edit; three
  numbers per node keep the file small and diffable.
- **TM-02 Elements are thin shells.** Capacity shared by part mass,
  then by area; conduction `k t L / d` between elements sharing an edge,
  `d` fold-corrected across a box's edge; `t` given or mass over density
  and area; `k` given, the material's, or aluminium 6061-T6's 167 W/(m K)
  (ASM Handbook via MatWeb). Rationale: spacecraft walls are thin; a
  through-thickness gradient needs solid elements, which the 3D model's
  surface parts do not have.
- **TM-03 A meshed network is solved sparsely; a lumped one as before.**
  Links as lists, Jacobi-preconditioned conjugate gradients (numpy only),
  radiative links by their secant conductance (symmetric). The periodic
  start judges a meshed network by its named nodes' capacity-weighted
  means. Rationale: a dense solve of a few thousand nodes is too slow and
  too large; keeping the dense path for lumped networks keeps their last
  digits; element-level judging made a thermostat-held unit's neighbours
  drift at the unit's pace and template 33's safe mode miss its 50 orbits.
- **TM-04 What the user typed lands on elements.** A contact on the
  touching element pairs by overlap area; other conductors, heat pipes
  and radiative links on the nearest elements of each end; dissipation
  and heaters by area; a thermostat reads the node's mean; limits against
  the coldest and hottest element. Two nodes that share a part (a box's
  panels by face entries) are joined only by the typed conductors.
  Rationale: the model the user built keeps its meaning, and a panel
  model with typed edge joints does not get its joints twice.
- **TM-05 Results stay per named node.** Mean, coldest and hottest
  element, exact flows between named nodes; the element temperatures go
  to the 3D map and to `thermal_<case>_elements.csv` and
  `thermal_<case>_element_temperature.csv`. Rationale: every table,
  finding, margin and record keeps its shape.
- **TM-06 Generate meshes by default.** The editor's Generate offers
  Meshed (the default, an element size suggested for about 1500 elements)
  or Lumped; `thermal --generate` meshes unless `--lumped`, with
  `--element-size`. `api.thermal_model` stays lumped unless asked.
  Rationale: the owner's words; the API keeps its behaviour for scripts.
- **TM-07 Templates 33, 34 and 48 are meshed.** 33 and 34: bus (two
  0.5 mm face sheets), arrays and radiator at 0.1 m; 48: the six panels
  (two 0.4 mm face sheets), two radiators and two array panels at 0.2 m;
  the units stay lumped. Ray-traced exchange refuses a meshed model.
  Rationale: the card's choice; the units are boxes whose gradients
  nobody reads, and meshing them would only slow the solve.
- **TM-08 The banded temperature map.** Run › Thermal › 3D model draws
  each element (each face of a lumped node) in the flat colour of its
  band: a discrete legend, `<` and `>` bands with a fixed range, element
  edges, a caption with the case and time, Plasma (default, UXP-6) or
  Rainbow, Export picture…. Rationale: the picture the owner showed;
  Plasma stays the app's colour-blind-safe default.
