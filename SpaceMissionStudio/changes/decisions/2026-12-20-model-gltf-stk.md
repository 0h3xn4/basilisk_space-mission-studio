## glTF for STK (GS-1 to GS-6, 2026-12-20)

Model editor review 2026-12, slice S15, backlog package P9. Builds on the
joints of slice S13 (ART-1 to ART-9).

- **GS-1 A separate export kind.** "glTF for STK" sits beside the plain
  glTF export, which stays byte for byte as before. The STK file has a
  node tree (one node per joint and part); the plain one keeps one node
  per part in the body frame, which other tools already read.
- **GS-2 AGI extensions are used, not required.** The file lists
  `AGI_articulations` and `AGI_stk_metadata` in `extensionsUsed` only, so
  every glTF viewer still opens it and simply shows the model still.
- **GS-3 One node per joint, inner joints inside outer ones.** A joint
  node sits at the hinge point with its x axis along the hinge, and
  carries one `xRotate` stage named "Angle" with the joint's limits. Its
  `initialValue` is the deployed angle, so the model opens deployed as in
  the editor. A part's mesh is placed in the frame of the innermost joint
  that carries it, at angle 0, so turning "Angle" in STK turns it exactly
  as the editor does.
- **GS-4 Attach points from mounted items, +z along the boresight.** STK
  attaches sensors along an attach point's +z axis, so each mounted item
  from the equipment list becomes a node with `isAttachPoint` whose +z
  is the item's boresight (or the body +z when it has none).
- **GS-5 Solar panel groups only from linked joints.** A joint linked to
  a solar array (decision ART-7) names its parts as that array's solar
  panel group. The efficiency is the power budget's panel efficiency in
  percent; with no power budget it is left out rather than guessed.
- **GS-6 Same axes as the plain export.** The top node turns the body's
  +z to glTF's +y, metres as units, as the plain glTF export does.
