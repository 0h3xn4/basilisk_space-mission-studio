## Solar arrays turning in the 3D view (2026-12-25)

The last part of follow-up FU-SAD, built on the model joints (model
editor S13, PR 548). The work ran under the owner's standing permission
(2026-12-13). No schema step and no result changes.

- **Decision SAD-11: Results › 3D View turns the model parts of the
  joints that name a driven solar array with the run's recorded drive
  angle, and supersedes SAD-7.** The parts turn about the array's
  deploy direction through its hinge (`hinge_position_b`), by
  `drive_angle`; a two-axis drive's parts first tip about the hinge
  line (deploy direction x cell normal) by `drive_elevation`. The
  joint's own hinge direction and angle are not used for this: the
  joint says which parts are the array, and the array says how it
  turns. The model must show the array at drive angle 0 (cells along
  `normal_b`). The panel's flexing is not drawn. A live run records no
  drive angle while it runs, so its arrays keep their initial angles; a
  driven array that no joint names stays as built, and an angle that
  was not recorded keeps the drive's start, each with a note. The page
  turns the triangles of the merged mesh from the model as built
  (`MV.turnArrays`), only when an angle changes;
  `engine.scene3d.turned_vertices` does the same in Python for the
  tests. Template 51's model gets a joint at each wing's hinge, at
  angle 0, so its run does not change. Rationale: a joint's hinge is
  most often the deploy hinge (the editor's **Solar array** button
  takes it from the array), not the drive's axis; the array's own
  geometry is what the run and the thermal model turn by.
