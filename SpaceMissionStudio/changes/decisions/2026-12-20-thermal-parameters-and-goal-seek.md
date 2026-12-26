## Named parameters and goal seek (GS-01 to GS-06, 2026-12-20)

Thermal review R12 (backlog package P8). A thermal engineer sizes a
radiator or a strap by trying values until a unit meets its limit. The
app could sweep a parameter, but not find the value itself, and a value
used in several fields had to be changed in each.

- **GS-01 Thermal section version 9, no scenario schema step.** The list
  `parameters` and a face entry's `area_scale` are version 9
  (`VERSION_FEATURES`). A model without them writes its old version and
  hashes as before (TW-01). 2.30 and earlier refuse a version 9 section
  with the spacecraft's name.
- **GS-02 A parameter sets fields by path.** It has a name, a value, an
  optional unit and `targets`, paths as a case's overrides name them. A
  case applies the overrides of `parameters[<name>].value` first, then
  each parameter on its targets, then the other overrides. So a case can
  move a parameter and still set one of its targets alone. A parameter
  cannot set another parameter, so there is no chain to resolve.
- **GS-03 No expressions.** A parameter copies one value to its targets.
  Expressions in fields would need a parser and their own error rules.
  The review's use cases (one emissivity on several faces, one
  conductance on several straps) need only the copy.
- **GS-04 `area_scale` scales a face's radiating area.** It multiplies
  the area that absorbs and emits, for a radiator sized beyond the 3D
  model. The mass, the mesh and the ray-traced view factors stay those
  of the 3D model, and the help says so.
- **GS-05 Goal seek by regula falsi with the Illinois step.** Both ends
  of the bracket are solved first; a target outside them is refused with
  both temperatures. The Illinois step keeps the bracket and converges
  superlinearly on the smooth, monotonic responses of a thermal
  parameter. It stops within 0.1 K or after 16 solves, and then gives
  the closest value as not converged.
- **GS-06 One goal seek, three entry points.** `thermal.goal_seek.seek`,
  `spacemissionstudio thermal --seek PATH=LOW,HIGH --goal
  NODE:max|min|mean=DEGC`, and the **Goal** row of **Studies**, which
  seeks the parameter chosen for the sweep. A sensitivity varies a
  named parameter, not its targets again.
