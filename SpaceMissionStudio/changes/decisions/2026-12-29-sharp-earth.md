## A sharper Earth in the 3D View (2026-12-29, requested by Burki)

- **GLB-1: the Earth close up is a pyramid of squares.** Its picture of
  4096 x 2048 was the limit: 10 km a pixel, about 20 pixels of the screen
  from a low orbit. One picture of the new size (32768 x 16384) would need
  almost 3 GB of graphics memory, and most cards take none so large. So
  `cpp/view3d/globe.cpp` draws squares of 512 x 512, each as fine as the
  screen can show, only those before the horizon and inside the picture.
  They are read in two threads of their own, coarse ones first. Until a
  square is there, the next coarser one shows. At most 128 squares are
  kept (about 180 MB of graphics memory), 32 in the reduced quality (45
  MB) at half the sharpness. The whole Earth at 4096 x 2048 stays: it is
  what a view from far away shows, and what is left when the squares are
  missing. The surface is also rounder: its cells get smaller with the
  squares.
- **GLB-2: Blue Marble: Next Generation, July 2004, with topography and
  bathymetry, down to 0.6 km.** It is the finest picture of the whole
  Earth in natural colours without clouds that we found with clear terms:
  NASA asks for its credit only (`docs/legal/DATA_TERMS.md`, item 10).
  July has the least snow in the north. Squares that say no more than the
  next coarser one are left out, which is most of the open sea. That makes
  about 90 MB, in files below the 10 MB that the repository takes. The
  squares are JPEG. WebP would save 15 MB, but the Qt of the Windows
  version cannot read it without one more package. Finer sources (Landsat,
  Sentinel-2) would add several GB for the whole Earth, and a download on
  request; the app works without the internet.
- **GLB-3: the dark blue of the deep sea is made lighter.** In the source
  it is almost black, and on the globe one could not tell the sea from the
  night. Land and shallow sea keep their colours. The manual says that the
  blue shows the depth of the sea, not its look.
- **GLB-4: the 2D map, the app icon and the web page use the new picture
  at its size of today.** The map has no zoom, so 4096 x 2048 is enough.
  The web page draws the view only where the C++ library is missing.
- **GLB-5: orbits, ground tracks and arrows have a width of their own** (the
  owner, the same day: "a little too thin"). OpenGL's own lines are one
  pixel of the screen, half as wide on a screen with a scale of 200 %. A
  geometry shader (OpenGL 3.3) makes them 2 px, and the arrows 2.5 px, times
  the screen's scale. The widths are in `theme/mission_view_style.py`. The
  circles of the stations and the lines of sight stay thin, so that the
  orbits stand out. The web page keeps its lines: WebGL has none wider.

Not done: clouds, lights at night, seasons, and the heights of mountains
as a shape. The file format and the results do not change.
