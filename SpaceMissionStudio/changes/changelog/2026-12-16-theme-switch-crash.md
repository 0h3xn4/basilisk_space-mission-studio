### Fixed

- **A theme switch no longer risks a crash when a widget goes during
  the restyle.** Qt restyles every widget from a list it makes before it
  starts; a widget deleted meanwhile (by Python's garbage collector, or
  as the last reference to a window went) was read later and the
  program stopped with an access violation (Windows) or a segmentation
  fault (Linux). Widgets now stay alive until Qt has finished.
