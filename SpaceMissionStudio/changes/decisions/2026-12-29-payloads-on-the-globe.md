## The payloads on the globe and the map (PAY-31, 2026-12-29)

- **PAY-31 (a payload is one more field of view):** a payload that looks at
  the ground gives its outline to `footprint.ground_looks`. It replaces the
  mounted camera whose look direction it uses. The outline is at least
  0.2° wide. **Why:** the globe, the map and the times of the targets then
  need no code of their own. A line of pixels is only metres wide, so a
  target could fall between two steps. The time at which a target comes
  into view moves by less than 0.2 s for that.
- Receivers are not drawn. **Why:** they reach to the horizon, and their
  strip would hide all others after an orbit.
