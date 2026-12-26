## Start, open, undo and type without a pause (RESP-4 to RESP-8, 2026-12-26)

After the calculations in the background (RESP-1 to RESP-3), these were the
longest pauses with nothing else running. Times: offscreen, 4 processors.

- **Decision RESP-4: the shading check casts all rays of a part at once**
  (`raycast.Scene.face_shadings`). **Why:** one cast costs nearly the same
  for 24 rays as for a thousand. Opening template 48 made hundreds of small
  casts (1.1 s, now 0.1 s). The shaded faces of all 68 template
  spacecraft are the same, number for number.
- **Decision RESP-5: Undo and Redo keep a live form that stays right.** A
  form is kept when its own part of the scenario is the same. What all
  forms share must be the same too: the names of the spacecraft and ground
  stations, the simulation mode and the environment's settings. A form with an edit
  not applied yet, with an error or with a value out of its range is built
  again, as before. Opening a file still builds every form.

  **Why:** every
  undo built the Environment form and each open spacecraft form again. The
  tree's problem counts also made a spacecraft form build all its sections
  at once. Now a section's problems are counted when it is built.
- **Decision RESP-6: the rest of the window is built in steps.** START-1
  shows Home first and then built the other areas in one go, which held the
  window for about 2 s. `MainWindow._build_rest` is now a generator, and
  the event loop takes its turn at each `yield`. A click, a key, a touch, a
  drag or a close first builds what is left. So does code that asks for a
  view. `MainWindow()` without
  `defer_areas`, and a start with a file, still build in one go.

  **Why not build each area at its first visit:** the areas share views and signals,
  and each first visit would have its own pause.
- **Decision RESP-7: a third warm-up loads Basilisk's orbit functions after
  the start**, in a worker, in turn with the other two. **Why:** the Orbit
  area needs a planet's gravitational parameter from Basilisk, and its
  first import took 0.35 s on the GUI thread. In the worker, the longest
  hold of the window was 24 ms.
- **Decision RESP-8: the checks wait for a pause in typing on the General
  page.** A letter typed in the name, the epoch or the description is kept
  at once. The checks and the views that show the scenario follow 0.2 s
  after the last letter, or before a save or a run. **Why:** they ran at
  each letter, and eleven letters typed in a second held the window for
  0.6 s. Now they hold it for 0.08 s in all. The other forms waited for a
  pause already (0.3 s).
