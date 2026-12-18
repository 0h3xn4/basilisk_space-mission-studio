## Libration-point orbits (LP-1 to LP-9, 2026-12-18)

The owner picked "Halo and Lyapunov orbits" on 2026-12-18 (42 review idea
I42-12): Sun-Earth and Earth-Moon L1 and L2, halo and planar Lyapunov,
rotating-frame results, one template, no station keeping yet.

- **LP-1: published methods only, own code.** The libration points solve
  the collinear quintic, the first guess is Richardson's (1980)
  third-order halo solution or the series' planar orbit, and Howell's
  (1984) differential correction with the state transition matrix makes
  the orbit periodic (two perpendicular crossings of the x-z plane). No
  code or data of NASA's 42 (NOSA) and no GMAT code. **Why:** the licence
  rule of the 42 review; the methods are textbook material.
- **LP-2: numpy only, own Dormand-Prince 5(4) integrator.** SciPy is not a
  dependency; a fixed-tolerance (1e-12) adaptive integrator with Newton
  refinement of the plane crossings is about 150 lines. **Why:** no new
  dependency (hard rule).
- **LP-3: the amplitude is the corrected orbit's.** A halo's amplitude is
  its largest out-of-plane distance from the point, a Lyapunov orbit's its
  largest distance along x, both measured on the corrected orbit (at its
  extremes, not on samples), and a secant iteration with natural-parameter
  continuation from 0.1 gamma reaches it. **Why:** the user gets the size
  they typed, not Richardson's linear amplitude, which differs by up to
  tens of percent for large orbits; continuation finds large orbits a
  direct correction misses.
- **LP-4: the instantaneous pulsating rotating frame.** The normalised
  state goes into EME2000 with the primaries' relative position, velocity,
  distance and its rate at the epoch (DE430 through Basilisk's SPICE), and
  the Sun-Earth system's smaller primary is the Earth-Moon barycentre.
  The amplitude is at the mean distance and scales with the real one.
  **Why:** the standard way to start a CR3BP orbit in the real ephemeris;
  the run then starts on the orbit's real geometry.
- **LP-5: no ephemeris-model correction and no station keeping.** The run
  propagates the CR3BP start state with real gravity, so the spacecraft
  leaves the orbit, typically within one revolution. The run says so: a
  `libration.departed` warning at 1.5 times the orbit's largest distance
  from the point. **Why:** the owner's choice of scope; station keeping is
  the follow-up.
- **LP-6: six flat `orbit.libration_*` fields, written only for the new
  type.** As the other types, the orbit stays one flat record; to_dict
  drops the six fields for the other types. **Why:** every existing file
  and hash stays as it was; only the schema version line changes.
- **LP-7: the run needs the Earth as central body and the system's other
  body as a third body** (validation). **Why:** the start state is
  Earth-centred, and without the Sun (Moon) the orbit has no libration
  point.
- **LP-8: the rotating-frame results are made after the run**
  (`engine.libration_series`), from `position_N` and the DE430 states at
  each sample, cached between chunks of a live run; a long run makes them
  again over the whole run. Frame R is added to the frame definitions.
  **Why:** no Basilisk module needed; the same ephemeris as the run.
- **LP-9: the editor does not convert to or from the type and has no
  live preview.** The three-body solution takes 0.3 to 5 s, more than the
  50 ms the GUI thread may take; the run gives the start state, the note
  the period. A trajectory view (x-y, x-z, y-z projections) is a
  follow-up; the plots show x, y and z in the rotating frame against time.
