## Solar array drives on eight more templates (SM-12, SAD-13 and SAD-14, 2026-12-28)

The owner asked for rotating solar panels in the 3D models. Template 51
got visible drives first (SM-11). Asked which other satellites should
get them, the owner answered "All of them" on 2026-12-28. The list was
the satellites of templates 03, 06, 26, 35, 36, 48 and 52, and the relay
of template 49.

- **SM-12 (which satellites get drives):** some satellites point
  their body at the Earth or along the orbit. They get drives, because
  their panels must follow the Sun on their own. A satellite that points its body at
  the Sun keeps fixed panels, as real ones do.

  | Templates | Wings | Drive |
  |---|---|---|
  | 03, 49 (the relay) | two, along the orbit normal | a drive with a slip ring, 4.0 kg, on a stand |
  | 06 | two of 1.8 m × 1.0 m, 8 kg | the same |
  | 26, 35, 36 | two of 0.84 m × 0.54 m, 2.2 kg | a small drive of at most 1.36 kg |
  | 48 | one of 1.2 m × 0.75 m, 4.2 kg | the small drive |
  | 52 | two of 1.05 m × 0.72 m, 3.4 kg | the small drive |

  The sizes and the masses of the drives are published
  (`docs/sources.md`). The stand, the yoke, the mass of a wing, its first
  mode, its damping and the 2 W that a small drive needs are estimates.

  Templates 26, 35, 36 and 48 keep 1.0 m² of cells in all. A strip of
  0.1 m² stays on the zenith face. It makes power when the wings are
  not on the Sun yet.
- **SM-12, how they run:** the wings of the templates with an attitude are
  solar arrays of the scenario, with Sun-tracking drives. So they turn in
  the run, they flex, and their power follows the Sun's angle. The wings
  were fixed parts of the body before. No scenario field is new.
- **SM-12, end stops:** the published small drive has a twist capsule for
  ±184°, not a slip ring. So the drives of 26, 35, 36, 48 and 52 stop at
  ±180° and turn back at 0.5°/s. In 26, 35, 36 and 48 this happens in the
  Earth's shadow, and the wing faces the Sun again before sunrise. The
  slip-ring drives of 06 turn on without a stop.
- **SM-12, equipment lists:** template 03 lists its two drives with 10 W
  and 9.2 kg. The two of template 26 have 4 W and 3.1 kg. The structure and the trim
  masses give that mass, so the dry mass stays the same.
- **SM-12, the thermal models:** the wings are nodes of their own, and
  their cells and backs follow the drives. Template 48 has a node for the
  drive too. It takes the place of a wing's node, so there are 39 as
  before. The wing on the Sun makes the bus about 1 K warmer. The thermal
  Monte Carlo then had the batteries above 30 °C in 8 of its 20 hot runs.
  So its two radiators grow from 0.091 and 0.217 m² to 0.095 and
  0.225 m².
- **SM-12, the badge of Explain:** it warned that the recording of 26, 35,
  36, 48 and 52 is too slow to show the wings flex. That is true, but it is
  no fault. A week at two samples a second would be 1.2 million samples of
  each output. So a spacecraft whose arrays all follow the Sun has a plain
  note there. The warning stays for arrays without such a drive.
- **SAD-13 (wings on drives in a run without attitude):** templates 03 and
  49 move each satellite as a point. Such a run can hold no solar array,
  and its results stay the same, number for number. Results › 3D View
  draws the satellite as it usually flies: the Earth side down and the
  axes of the drives along the orbit normal. Each wing turns so that its
  cells face the Sun as well as one axis can.

  The view finds the wings by the names of two joints, `<wing> drive` and
  `<wing> hinge`. The note above the view says that this is a drawing. A
  satellite without such joints stays along the inertial axes.

  Rationale: a rotating wing on a satellite that does not turn with its
  orbit would look wrong. A new scenario field for a drawing alone would
  change the file format.
- **SAD-14 (the planner counts the solar arrays):** Run › Plan took only
  the panel of the power budget. The power of the solar arrays and of
  their drives was missing, so a plan showed a battery that ran empty.
  The planner takes each array now as its drive allows: fixed, about one
  axis, or about two. The design of the planner asked for the arrays
  from the start, so this is a fix.

  In an orbit of template 26, the wings make 358 Wh in the planner and
  359 Wh in the run. The time that a drive needs to turn, its end stops
  and the flexing are left out.
