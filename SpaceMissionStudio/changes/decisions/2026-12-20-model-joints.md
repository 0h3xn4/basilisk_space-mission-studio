## Joints in the 3D model (ART-1 to ART-9, 2026-12-20)

Model editor review 2026-12, slice S13 (articulation), backlog package
P9. Scenario schema 17.

- **ART-1 A joint is a hinge on the model, not on a part.** The model
  gets `joints`, each carrying parts and groups (a group with its
  subgroups). A wing made of several parts, or a group from S12, turns
  as one. Only revolute joints: every hinge the review and STK's
  articulations name for a spacecraft (arrays, antennas, booms) turns.
  A sliding joint can come later as a `kind` with a default.
- **ART-2 Angle 0 is the parts as placed.** Placements stay the model's
  one pose; a joint turns its parts from there by `angle_deg` (the
  deployed model) or `stowed_angle_deg` (the stowed configuration, when
  set). A joint at 0 is skipped, so a model with no joints, or only
  joints at 0, places its parts bit for bit as before: every template's
  golden output is unchanged.
- **ART-3 Results follow a non-zero deployed angle.** The review asked
  for facets to follow joint angles, off by default. The default angle is
  0, so nothing moves until a user sets an angle; then facets, mass
  properties and the run follow it, as they follow a part the user turns.
  No separate switch: a second way to say "turned" would be one more
  thing to get wrong.
- **ART-4 A stowed pose wins over a joint.** A part with its own stowed
  pose (the Stowed tab) keeps it in the stowed configuration; joints turn
  only the parts without one. Existing stowed models are unchanged.
- **ART-5 Nested joints, inner first.** Two joints may share parts only
  if one carries all the parts of the other (a panel hinge on a yoke).
  The joint that carries fewer parts turns first, then the outer one
  turns everything, whatever the list's order. Two joints carrying the
  same parts, or overlapping sets, are refused.
- **ART-6 The Deploy slider is a view.** It shows every joint between
  its stowed angle (0 %) and deployed angle (100 %) in the 3D view only,
  as the Stowed tab's view switch does. It changes neither the model nor
  what OK applies.
- **ART-7 A joint can be a solar array.** `solar_array` names one of the
  spacecraft's `solar_arrays`; the Joints tab can take the line from the
  array's root hinge (axis normal x deploy direction, through the hinge
  point) or its drive axis (the deploy direction). It changes no result:
  the flexible array and its drive stay the engine's
  (`SolarArrayConfig`). The glTF export (S15) uses it to name solar
  panel groups. The array must exist (checked with the spacecraft).
- **ART-8 Placement edits are at angle 0.** The part form, the Place row
  and the view's handles move a part where it is placed, before its
  joints turn it. That keeps one meaning for a part's position.
- **ART-9 Schema step 17.** `joints` is optional and written only when
  set, but a file with joints cannot open in a version without them, so
  the file says 17. The migration only sets the version, as the steps to
  6 to 16 did. Renaming a part or group renames it in the joints, taking
  a group apart leaves its parts and subgroups in the joint, and deleting
  a joint's last part removes the joint.
