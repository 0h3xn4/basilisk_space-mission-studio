### Fixed

- **The window answers while it is still being built after the start.**
  Home shows after about a second, and the other areas are built behind it.
  That held the window for about 2 s. It is now done in about 45 short
  steps, and the longest hold is about 0.25 s (4 processors). A click or a
  key during that time first builds what is left.
- **Detailed scenarios open faster.** The check for spacecraft faces in
  shade casts all rays of a part at once. Opening the detailed thermal
  example (template 48) took 1.3 s and takes about 0.35 s now. The result
  is the same.
- **Undo and redo are faster.** They keep the forms whose values do not
  change. Undo of the scenario's name took about 0.4 s and takes about
  0.1 s now.
- **The first visit to Orbit no longer stops the window.** Basilisk's orbit
  functions load in the background after the start, not in the first visit
  (0.35 s before, 0.03 s now).
- **Typing on the General page is smooth.** The checks ran at every letter
  of the scenario's name, epoch or description. They now run once, when you
  pause for 0.2 s, and before a save or a run.
