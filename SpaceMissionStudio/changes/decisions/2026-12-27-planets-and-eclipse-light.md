## Eclipse light and real central bodies (VW-13 to VW-17, 2026-12-27)

From the second 42 review, ideas I42-45 and I42-47. No schema step, and no
result of a run changes. Nothing comes from 42's source or data.

- **VW-13 The light on a spacecraft is the run's own.** The view takes
  `<spacecraft>.eclipse.illumination_factor`, and in a live run the same
  message of Basilisk's eclipse model. A run that does not track the Sun has
  no such number. Then the spacecraft stays lit. The factor only weakens the
  direct light, so a spacecraft in the umbra can still be seen.
- **VW-14 Another body turns by the IAU model of `pck00010`.** The app reads
  the numbers of the installed kernel itself (`engine/body_rotation.py`). SPICE
  is not safe to use in two threads, and a live run uses it in its own. A test
  compares every body with SPICE, to 1e-9. The Earth keeps the frames of its
  ground track.
- **VW-15 The Sun around another body comes from the mean orbits** of VW-10.
  They are within half a degree of the ephemeris, which is enough for light.
  Eros has six elements of its own, fitted to NAIF's `eros_1900_2100.bsp` for
  2000 to 2050 (0.4 degrees at most). The view around the Sun does not show
  Eros.
- **VW-16 Only maps whose terms clearly allow it.** Mars, Mercury, Venus and
  the Moon are public-domain mosaics of the USGS. Jupiter is a NASA/JPL image
  under JPL's image policy (`docs/legal/DATA_TERMS.md`, item 16). They add
  9.4 MB. Eros uses the shape file that its gravity needs anyway. Without the
  file, Eros is a sphere of its mean radius.
- **VW-17 Colours that are not the eye's are said so.** Venus is a radar map
  with a tint, because the eye would see only clouds. Mercury's bands reach
  into the infrared and would look blue, so the view uses their mean.
