### Fixed

- **The window opens as fast again as before 2.36.0.** In 2.36.0 every
  template got a detailed 3D model, and Home read and checked each model
  in full to show the cards. That doubled the time the window took
  to build (0.85 s to 1.72 s on one test machine). Home now reads only
  what a card shows. Opening a template still reads and checks the whole
  file.
