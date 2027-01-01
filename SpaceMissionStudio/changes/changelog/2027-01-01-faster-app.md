### Changed

- **Runs end sooner.** A run read all its results again after each of its
  60 parts, and that was up to 95 % of its time. Now it reads them at the
  end, and with the Live plot on for at most about a fifth of the time
  (decision FAST-1). The results are the same.
  For example, the robotic arm (template 53) needs 6 s, before 84 s, and the Sun
  pointing example (template 19) 4 s, before 53 s. All 57 templates together
  need about a third of the time they needed.
- **The orbital elements of the results are calculated in C++** (decision
  FAST-2), with the same numbers as before and about 250 times faster.
- **The app starts faster.** Home shows after about 1.2 s, before 1.6 s
  (decision FAST-3).
- **The end of a run holds the window half as long.** A scenario opens in
  about four fifths of the time, and Undo needs about half (decisions FAST-4
  and FAST-6).
- **CSV files are written about ten times faster**, with the same bytes
  (decision FAST-5).
- **Dialogs give their memory back when they close.** The template wizard
  kept about 9 MB for each use, and the satellite gallery 5 MB (decision
  FAST-8).
