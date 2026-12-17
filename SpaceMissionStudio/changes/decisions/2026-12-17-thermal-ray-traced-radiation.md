## Thermal ray-traced radiation (thermal review R8, TW-10 to TW-13, 2026-12-17)

Thermal wave 2, slice R8, under the owner's standing permission and the
recommended option of the wave's decision card ("all opt-in, results
unchanged"). Review decision D-4 is answered the same way: off by
default for every model, and no template turns it on.

- **TW-10 `radiation` options, section version 4, off by default.**
  `shading`, `exchange` (booleans), `shading_samples` (16 to 4096, 64)
  and `view_factor_rays` (100 to 200000, 4000). Written only when an
  option is on (TW-01's rule), and only the ray counts that differ from
  the defaults. Rationale: the results change when it is on, so every
  template keeps its golden files, hashes and results.
- **TW-11 Shading of the direct sunlight only, one cast per Sun direction
  within 1 degree.** The lit fraction multiplies the solar term
  (`Environment.fluxes(shading=)`, the T-06 hook); albedo and planetary
  infrared are not shaded. Rationale: direct sunlight is the large term
  that a deployed part blocks; grouping directions keeps a turning
  spacecraft at one cast per degree (template 33: 11 casts, about 0.1 s).
  A hit on the face's own convex part is a grazing ray's rounding and is
  not a shadow.
- **TW-12 Monte Carlo view factors on the outer faces, Gebhart exchange,
  symmetric links.** Cosine-distributed rays from stratified points on
  each face, a fixed seed; a hit is put on the face of the nearest
  sample point of the part it meets. Each face's emission to space is cut
  to `B_space` (`FacetOptics.space_view`); two nodes get one link
  `(G_ij + G_ji) / 2`. Rationale: the solver already takes radiative links
  between nodes, so the exchange needs no solver change; making the link
  symmetric removes the Monte Carlo imbalance and conserves energy. The
  shares of every face still sum to 1.
- **TW-13 What is not traced.** Flexible arrays (not in the ray-cast
  scene, T-37), inner faces (the typed radiative links stay, with a note
  when a pair has both), a face in no node (a ray that meets it is lost
  to space, as that face's own heat is). Rationale: each needs data the
  model does not have yet (a moving scene, inner geometry, the face's
  node); the notes and the limitations page say so.
- **The rules `thermal.shading` and `thermal.margin` name no
  parameter.** `Rule.parameter` names a registered tuning parameter, and
  `thermal.margins.uncertainty_k` and `thermal.radiation.shading` are
  scenario fields: the rule text names them instead.
  `tests/test_findings.py` requires a registered name.
