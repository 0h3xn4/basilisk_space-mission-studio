### Fixed

- **Ray-traced arrays no longer sit inside the wings drawn for them**
  (decision MA-05). With **Arrays** on, a 3D model's drawn wing stayed in
  the traced scene beside the array's panel. The panel then got no
  sunlight and saw no space, so the wings came out far too cold (about
  -256 deg C in template 27). The parts drawn for a traced array now
  leave the scene. If you used ray-traced **Arrays** in 2.32.0 or 2.33.0
  on a model with drawn wings, solve it again.
