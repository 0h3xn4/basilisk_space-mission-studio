### Fixed

- **Windows: Visual Studio is no longer left out of the compiler list
  when it is slow to set up** (Settings › Firmware, Find Compilers).
  Setting up MSVC's environment (`vcvars64.bat`) usually takes about
  6 s, but took 55 s once on a busy machine, close to the old limit of
  60 s. The limit is now 180 s, and Cancel stops this step as it stops
  the others. When Visual Studio is installed but its C++ compiler
  cannot be set up, the search now says why in its notes, for example
  "Visual Studio's C++ compiler could not be set up: vcvars64.bat did
  not finish in 180 s", instead of leaving it out without a word.
