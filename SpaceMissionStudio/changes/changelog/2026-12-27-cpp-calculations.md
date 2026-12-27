### Changed

- **Thermal analyses and shadows are much faster in the Linux package.**
  The ray tracing and the thermal solver now run in C++. One solve of
  the thermal examples (templates 33 and 48) takes a seventh of the time.
  Rays are 7 to 28 times faster. The window goes on answering while they
  run.

  The results stay the same. An install from source uses the Python code, as
  before (CPP-7).
