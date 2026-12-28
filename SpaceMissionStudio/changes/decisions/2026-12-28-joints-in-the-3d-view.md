## Arms and booms in the 3D View (MB-37 to MB-39, 2026-12-28)

What Results › 3D View and a live run draw of the segments of schema 39.

- **MB-37 (the name joins them):** a joint of the 3D model with the name of
  a segment says which parts the segment carries. The view moves them as the
  run recorded the joints. A part that several of these joints carry goes
  with the outermost segment. **Why:** the model already has joints that
  carry parts, and solar arrays use them in the same way. A new field in the
  scenario file would say the same thing twice.
- **MB-38 (a box when there is no part):** a segment that no joint of the
  model names is drawn as the box of even density that has its mass and
  inertia, and a note says so. **Why:** you see the arm move before anyone
  has drawn it. The box also shows a wrong inertia at a glance. A box from
  the joints alone would need lengths that the scenario does not have.
- **MB-39 (places, not angles, go to the view):** the C++ view gets a turn
  and a shift for each segment and frame. **Why:** hinges and sliders in a
  chain of any length then need the same few lines there, and the rule
  where a segment goes stays in one place, `engine.arms`. The files of a
  view get a few numbers more for each frame.
