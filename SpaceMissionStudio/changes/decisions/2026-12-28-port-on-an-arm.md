## A port on an arm (MB-30 to MB-33, 2026-12-28)

The sixth step of multi-body simulation: an arm that catches a spacecraft,
moves it and lets it go.

- **MB-30 (the port names its segment):** `port_1_segment` names a segment
  of spacecraft 1, and the port is given with every joint at zero.
  **Why:** the segments are given in the same way (MB-2), so one drawing
  gives both. A port in a frame of the segment would need a second frame
  that the user cannot see.
- **MB-31 (what the frequency means):** `frequency_hz` is the lowest
  frequency of the pair with the joints held. The longest step comes from
  the pair with its joints on their motors, at the start and at the last
  targets. **Why:** the frequency describes the latch, not the arm. The
  step must hold for the motion that the run really has.
- **MB-32 (an arm lets go without a push):** a separation speed is refused
  with a port on a segment. **Why:** the push acts between the centers of
  mass of two rigid spacecraft. On an arm it would first turn the joints,
  and the set speed would not come out.
- **MB-33 (the motors keep their gains, and a finding warns):** the app
  does not change the gains of an arm that carries a spacecraft.
  `docking.soft_arm` warns when its frequency falls below half. **Why:** a
  real controller does not know its load by itself, and gains that change
  in a run would hide the effect that the user needs to see.
