### Changed

- **Runs end sooner.** A run read all its results again after each of its
  60 parts, and that was up to 95 % of its time. Now it reads them at the
  end, and while the Live plot is on only as often as it costs at most a
  fifth of the time (decision FAST-1). The results are the same. Examples:
  the robotic arm (template 53) needs 6 s, before 84 s, and the Sun
  pointing example (template 19) 4 s, before 53 s. All 57 templates together
  need about a third of the time they needed.
- **The orbital elements of the results are calculated in C++** (decision
  FAST-2), with the same numbers as before and about 250 times faster.
- **The app starts faster.** Home shows after about 1.2 s, before 2.0 s
  (decision FAST-3).
- **The end of a run holds the window half as long**, and a scenario opens
  and Undo works in about two thirds of the time (decisions FAST-4 and
  FAST-6).
- **CSV files are written about ten times faster**, with the same bytes
  (decision FAST-5).
