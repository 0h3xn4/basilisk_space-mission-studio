## The remaining modules of a step in C++ (2026-12-30)

The third part of the move of the app's own code of each step
(STEP-1 to STEP-10). No Python module works in a step of the 55 examples that run.

- **STEP-11. A C++ module has its Python version beside it.**
  `engine/native_modules.py` gives each C++ module the names of its Python
  version. The Python one is built with the same arguments and works out the
  settings. So a rule of a setting is written once.

  A value override sets a number of that Python module, and the C++ one takes
  its settings again. An override therefore acts as before, also on a number
  that the C++ module keeps under another name. All 299 numbers that an
  example can override in these modules were tried, one by one.
- **STEP-12. The noise keeps its stream.** The noise of a sensor comes from
  NumPy's random generator. Its C library cannot be part of the extension,
  because it needs a newer glibc than the packages promise. The C++ sensor asks NumPy
  for 4,096 numbers at once and uses them one by one. The seed gives the same
  noise as before, and one step in some thousand calls Python.
- **STEP-13. New code of a step is C++.** A new module of the app that works
  in each step of a run goes into `cpp/step_modules`. This follows NP-1, which
  asks the same of time-critical code.
- **STEP-14. What stays in Python, and why.**
  - The aging of solar cells sets the efficiency of Basilisk's panels.
    `bsk-sdk` has no header of the panel, so C++ code outside Basilisk cannot
    reach that number. It takes about 3 microseconds a step.
  - A plugin's own module, atmosphere or override is the user's Python code.
    A message override plays a file and needs no speed.
  - The probe of a debug run reads any value that the user chooses. The probe
    of the live 3D view takes a picture some times a second. NP-2 lists both.
  - The benches of `fil/` and the software link of an install without the C++
    libraries are on the list of NP-2 too.
