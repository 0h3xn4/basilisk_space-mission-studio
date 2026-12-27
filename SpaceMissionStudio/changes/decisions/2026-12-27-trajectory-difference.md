## Trajectory difference of two runs (TD-1 to TD-6, GMAT review GM-08, 2026-12-27)

- **TD-1 (a tab of Compare):** the comparison of runs is already there, with
  the base and the ticked runs. The plot is the one of the Plots tab, with
  the differences as more entries of its series list.
- **TD-2 (the axes of the base run's orbit; inertial velocity):** as orbit
  determination tools report it. Results › Relative Motion keeps the rate
  in the turning frame, which is what a formation needs.
- **TD-3 (matched by date):** two runs with different epochs compare where
  they overlap, with the leap seconds between them.
- **TD-4 (Hermite interpolation, four samples):** linear interpolation of a
  low orbit at 60 s is wrong by up to 4 km.
- **TD-5 (the comparison JSON stays as it is):** the difference is printed
  only with `--trajectory`, and `--csv` writes files of their own.
- **TD-6 (an ephemeris file in Compare):** File › Open ephemeris as run...
  replaces the open scenario, so its run never stood beside the runs to
  check. Compare lists the file itself, as the base, and keeps nothing.
