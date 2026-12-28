## Deployment during a run (MB-9 to MB-12, 2026-12-28)

The second step of multi-body simulation: arrays and booms that open.

- **MB-9 (a spring hinge is a joint of an arm):** a folded array is a chain
  of the segments of MB-1, with `drive` "spring". The joint is locked with
  Basilisk's `motorLockInMsg` until its move, and then its spring and
  damper pull it to the target. **Why:** one way to describe what moves.
  The flexible solar arrays stay as they are, for arrays that are open
  from the start.
- **MB-10 (the latch is a stiff spring, not a lock):** at its target the
  joint gets the spring and damper of the latch, at the angle that it has
  then. **Why:** Basilisk's lock sets the joint's rate to zero and gives
  the body nothing for it, so the angular momentum of the joint would be
  lost. With a lock that waits for rest, a joint in a controlled run
  latched about 300 s after it had opened, because the body's own motion
  kept it moving. The stiff spring keeps the momentum, and shows the shock
  and the swing that an engineer looks for. The user gives a frequency,
  which a structure's analysis or test has.
- **MB-11 (solar cells):** the cells of a segment are Basilisk's
  `simpleSolarPanel` on the segment's own state, with the efficiency of
  the power system, as for flexible arrays. **Why:** the power then
  follows the angle of the joint.
- **MB-12 (covered cells):** cells that a neighbour covers make no power
  before the segment's first move, with `cells_covered_until_move`.
  **Why:** the app does not compute shade between segments, and the time
  on battery before the array opens is a thing to design for.
