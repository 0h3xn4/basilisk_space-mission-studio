## Proximity operations: relative motion of two spacecraft (I42-13, 2026-12-18)

- **PX-1. The relative states are worked out after the run, from its
  `position_N` and `velocity_N` series, and never added to the run's
  results** (`engine/relative_motion.py`). Rationale: the review asked
  for no format change; adding series for every pair would change the
  golden files of the templates with two spacecraft or more, the Plots
  list and every export. The page and its CSV give the same numbers.
- **PX-2. The frame is the chief's Hill frame H of `engine.frames`**
  (x radial out, y along-track, z orbit normal; Basilisk's `hillFrame`
  and `rv2hill` convention, Schaub and Junkins section 14.3), labelled
  with the proximity-operations names R-bar, V-bar and H-bar. The
  velocity is seen in the turning frame, with the frame's rate
  `|h| / |r|^2` about the orbit normal only, as `rv2hill`. R-bar is
  drawn up, away from the central body. Rationale: one frame name in the
  whole app; a test checks the states against `rv2hill` and against the
  Clohessy-Wiltshire solution of two independently integrated orbits.
- **PX-3. The keep-out sphere's radius is a view setting**, kept in the
  app's `settings.ini` (`relative_motion/keep_out_m`, 200 m to start),
  not in the scenario. Rationale: the review asked for "a view setting
  only"; a scenario field would be a schema step for a display choice.
- **PX-4. A separate page, Results › Relative Motion, not a mode of the
  3D View.** The chief-centred view is a Plotly 3D figure (the
  `InsightPlot` web view the Monte Carlo and SIL pages use), shown after
  the 3D View tab only while the run has two spacecraft or more.
  Rationale: the 3D View's files belong to the thermal 3D readouts work
  (thermal coherence S4); Plotly gives the grid, axis titles with units
  and true-to-scale axes (`aspectmode: data`) without new code.
- **PX-5. The page starts with a formation follower and its chief**
  (an ROE formation's or phasing keeping's `chief_spacecraft`), else the
  first two spacecraft in the scenario's order. Rationale: the pair a
  formation scenario is about.
- **PX-6. Lengths show in metres up to a greatest range of 10 km, in km
  from there.** Rationale: proximity operations are read in metres; a
  phasing pair tens of km apart reads better in km.
- **PX-7. A deputy recorded at other times than the chief is
  interpolated linearly onto the chief's samples where both exist, and
  the page says so in a note.** Rationale: the usual run records every
  spacecraft at the same times, so this is only a fallback; a note keeps
  it from being silent.
- **PX-8. Written from published methods only** (Clohessy and Wiltshire
  1960; Schaub and Junkins), not from NASA 42's code, whose NOSA 1.3
  licence is not compatible with the EUPL (42 review, section 6).
