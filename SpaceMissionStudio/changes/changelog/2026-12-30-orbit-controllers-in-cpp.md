### Changed

- **Long runs with station keeping or formation flying take a quarter of the
  time.** The controllers of station keeping, phasing, formations, constant
  thrust and finite burns are in C++ now. Together with the first fourteen
  modules, 40 days of six such examples take 70 s instead of 289 s.
  Results change by rounding only. Formations under the continuous control law
  were already sensitive to it: `docs/changes.md` has the numbers.
