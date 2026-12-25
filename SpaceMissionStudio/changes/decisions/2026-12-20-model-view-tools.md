## 3D view tools and new part masses (S4-9 to S4-15, 2026-12-20)

The rest of the model editor review's slice S4 and the open part of
ME-14 (backlog package P9). No scenario field, no engine change, no
schema step.

- **S4-9 New parts start at 0 kg.** The review's fix was "start new
  parts at 0 kg with a needs-a-mass marker, or ask". Asking adds a
  dialog to every Add; the marker is quieter and the 0 kg note on the
  form already existed (MR, S7). The row of a part that counts toward
  the mass with 0 kg ends in "needs a mass". Two tests that read the old
  default masses now set those masses (80 kg and 6 kg) before they
  check the same totals (test changes of the same name).
- **S4-10 A second menu, Tools.** The Display menu keeps its three
  switches (a test names them). Labels, grid, section, handles and
  Larger view go in a Tools menu beside it, so the bar keeps its width
  at the editor's smallest size. The keys L, G, H and M work, as 1 to 7
  and F do, only while the view has the focus.
- **S4-11 The grid is the body x-y plane through B.** That is the plane
  the positions are measured from. The spacing is 1, 2 or 5 times a
  power of ten, about ten lines across the model, and its value is
  written at a corner. It is no snap grid: the handles move by their own
  step.
- **S4-12 The section is a view of the meshes only.**
  `model3d/section.py` cuts each shown part's triangles at the plane and
  keeps one side, in the same winding; the cut is outlined, not capped.
  The plane starts at the middle of the model along its axis. Facets,
  mass properties and results always use the full meshes.
- **S4-13 Handles are clickable markers, not drags.** Plotly's 3D scene
  has no drag of a trace, so the move handles are cones on the six sides
  of the selected part's box and the turn handles are a ring about each
  body axis with a + and a − marker. A click moves or turns the part by
  a step set under the bar (0.05 m and 15 deg at first) in the body
  frame, through the S5 placement helpers, so a part in a group moves
  along the body axes too. Each click is one undo step.
- **S4-14 No handles on the stowed model.** They change the deployed
  placement; while the Stowed tab shows the stowed model they are not
  drawn. The thermal views, which share the widget, get labels, grid and
  section but no handles and no Larger view.
- **S4-15 Larger view hides the parts list, the form and the bottom
  tabs** and gives them back; the tabs stay hidden when the Spacecraft
  model area asked for that (its Parts page). The default share of the
  view grows from 570 to 610 of 1,280 px; the form keeps its 460 px
  minimum and scrolls.
