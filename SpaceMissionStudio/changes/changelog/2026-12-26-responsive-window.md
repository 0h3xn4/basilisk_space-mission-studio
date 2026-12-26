### Fixed

- **The window stays usable while something is calculated.** The window
  froze again and again during a thermal solve, a run or another
  calculation in the background. Each step of the drawing waited for the
  calculation, so one repaint could take 0.6 s to several seconds instead
  of 9 ms. The calculation now hands over in a tenth of a millisecond, and
  Qt asks Python far less often while it draws. A thermal solve blocked
  the window for 60 % of the time before, and for 16 % now (template 23,
  4 processors).
- **Live plots no longer stop the window during a long run.** Each update
  took about 70 ms for every line with more than 10,000 samples, also
  when Results was not shown. It takes about 1 ms now. The points drawn
  are the same.
