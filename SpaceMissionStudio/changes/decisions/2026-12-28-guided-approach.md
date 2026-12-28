## Guided approach to a port (MB-25 to MB-29, 2026-12-28)

The fifth step of multi-body simulation: a spacecraft that flies to the
port of another one.

- **MB-25 (the approach belongs to the docking):** `approach` is an
  optional part of a docking, and spacecraft 2 flies. **Why:** the ports,
  their axes and the capture are already there. An approach on the page of
  the spacecraft would have to name them a second time.
- **MB-26 (Basilisk's control around our path):** the force comes from
  Basilisk's `inertialCartFeedback` and the attitude error from its
  `attTrackingError`. The app adds the path, the limit of the force and
  the change of the guidance. **Why:** the laws are the work of Basilisk's
  developers and tested there. The path depends on the ports, which
  Basilisk does not know.
- **MB-27 (an ideal force at the center of mass):** the force has any
  direction and any size up to a limit. The propellant is computed, but it
  does not leave the spacecraft. **Why:** few users have the places and
  directions of all thrusters at this stage, and a set that cannot push in
  every direction would fail for reasons that have nothing to do with the
  approach. A real set of thrusters is the next step of detail, and the
  page says that it is left out.
- **MB-28 (what flies against it is refused):** the spacecraft that flies
  needs an attitude mode that can point. It cannot have an orbit control
  such as station keeping. **Why:** two controls of one orbit
  work against each other, and the result would look like a fault of the
  approach.
- **MB-29 (both let go when joined):** at the capture the force ends and
  the attitude control of spacecraft 2 gets no error, so spacecraft 1
  holds the pair. After a separation its own mode comes back, and the
  approach does not start again. **Why:** two controls on one joined body
  work against each other through the port (`docking.two_controls`).
