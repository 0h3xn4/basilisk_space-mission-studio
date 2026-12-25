## Plot views in other frames (PF-1 to PF-6, 2026-12-20)

Backlog slices TR-R4-17 (ECEF), TR-R4-18 (RTN/LVLH) and TR-R4-19 (the
frame choice on the plots), in one pull request. No schema step, no
change to a run or a golden file.

- **PF-1 Own module `engine/plot_frames.py`.** The backlog named
  `engine/frames.py`. The Earth's orientation comes from
  `operations.geometry`, which imports the engine; in `engine/frames.py`
  that made a new import cycle (`tests/test_import_layers.py`). Nothing
  in the engine imports the new module, only the GUI.
- **PF-2 ECEF is the run's frame P.** The plot turns N into the frame
  the run used for the Earth, as `operations.geometry.earth_dcm`
  chooses it: ITRF93 (ERFA IAU 2006/2000A, UT1 as UTC, no polar motion)
  when the IERS files cover the run, else IAU_EARTH. The ITRS is built
  as `c2t06a` builds it, with the precession-nutation matrix taken hourly
  and interpolated: within 1e-10 of `c2t06a` (under 5 mm at the
  geostationary radius) and 0.12 s instead of 7 s for 259 200 samples
  (30 days at 10 s), so a plot redraw stays short. Other central bodies:
  no ECEF (the plot stays as recorded); their run records no orientation
  at the plot's samples.
- **PF-3 A velocity in ECEF is relative to P:** `[PN] v + [PN]' r`, the
  rate from a central difference of +-30 s (truncation and the round-off
  of the float time each under 1e-5 m/s at the geostationary radius). A
  delta-V is only turned.
- **PF-4 One orbit frame, RTN = the Hill frame H.** R radial out, N
  along r x v, T = N x R, as frame H of `engine.frames` and the RTN of
  manoeuvres. A separate LVLH with z to nadir is not offered: the same
  axes in another order would read as a different answer. A velocity in
  RTN is the inertial velocity in RTN components (radial and horizontal
  speed), not the velocity seen from the turning frame. The orbit frame
  is the spacecraft's own state at the same samples; burn series use the
  position and velocity at the burn. Stations and planets have none.
- **PF-5 Display only.** The run, the golden files, Export CSV, reports
  and the reproduction bundle stay in N. **Export all** writes the CSV
  of each shown plot as before and, for a plot in another frame, also
  the shown values (`<spacecraft>.position_ECEF.csv` and the like) with
  a `# frame:` line that names the frame and the recorded series. The
  readout shows the framed values; **Why this value?** is off for them
  (no recorded trace). A compared run is shown in the same frame, or not
  at all when the frame cannot be computed for it.
- **PF-6 A record without its central body** (1.3.1 and earlier, and
  hand-built results) counts as Earth-centred: every run of those
  versions was.
