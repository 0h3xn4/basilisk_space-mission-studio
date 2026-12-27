## Solar arrays turn without a joint and in a live run (SAD-12, 2026-12-27)

- **Decision SAD-12: Results › 3D View turns every driven solar array that
  the model shows, live as well.** This extends SAD-11. Burki asked for
  arrays that turn by themselves, "during simulation" too.
- **The parts are found by their place.** With no joint that names the
  array, its parts are those that lie wholly in its panel
  (`engine.scene3d.array_parts`). The panel goes from the hinge to the tip,
  over the array's width. A part may reach out of it by 10 % of the panel's
  smaller side.

  The parts must cover half the panel's length and width. So a bracket at
  the hinge is not taken for the array. A joint that names the array still
  decides, and its parts are not given to another array. If the model shows
  no such part, a note says so.
- **A live run gives the angles.** The probe reads the messages from which
  the results take `drive_angle` and `drive_elevation`. It only reads, so no
  result changes (tested bit for bit with template 51).
- **No file changes.** The scenario format and the results are as before.
