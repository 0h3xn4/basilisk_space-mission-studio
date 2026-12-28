## GT-1: a ground track has another colour than the orbit (2026-12-28)

The owner asked for it: the orbit and its ground track had the same
colour, and on the globe they cross on the screen.

- `palettes.GROUND_TRACKS` holds one light colour for each of the eight
  spacecraft colours. One colour for all tracks was not taken: the tracks
  of several spacecraft must stay apart.
- The globe (the C++ view and the web page) and the 2D map take the same
  list, in every theme.
- The colours were searched by CIEDE2000 difference. A track differs from
  its own orbit by 19.6 or more, and by 14.4 or more with a simulated
  colour-vision deficiency. With such a deficiency, a track can still look
  like the orbit of **another** spacecraft (5.8 at the least, sky blue and
  violet). The orbit is in space and the track is on the ground, and the
  labels and the legend name the spacecraft.
- The marker on the map and the dot of a label keep the orbit's colour.
  The map's legend draws the marker on the track's line, on a dark ground,
  because the light lines do not show on a white panel.
- The orbit design and radiation belt maps draw no orbit line. They stay
  as they are.
