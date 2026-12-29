## Altimeters as a payload (PAY-21 to PAY-23, 2026-12-29)

- **PAY-21 (one kind for radar and laser):** the kind `altimeter` has a
  `sensor`, and the menu of **Add** has an entry for each. **Why:** the
  ground track, the averaging and the sum of the errors are the same. Only
  the pulse and its echo differ.
- **PAY-22 (the user gives the turns, the app gives the nearest repeat):**
  the page shows by how much the altitude must change for an exact repeat.
  It does not change the orbit. **Why:** the number of days is a choice of
  the mission: short for the tides, long for a dense net of tracks. The orbit
  belongs to the whole spacecraft, not to one payload.
- **PAY-23 (the mean axis of the orbit):** the repeat uses the semi-major
  axis without its swing by J2. **Why:** the axis at one time is up to 10 km
  off, and 1 km changes the track by about 90 km in ten days.
