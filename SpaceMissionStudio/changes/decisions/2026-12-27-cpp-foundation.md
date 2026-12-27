## The C++ part: how it fits together (CPP-1 to CPP-6, 2026-12-27)

The owner asked for the app in C++, because it is slow to use. Basilisk
stays as it is. Its runs are prepared as its developers intend. The app
uses nothing proprietary of a large technology company, and its new 3D
views and plots use nothing from the web.

- **CPP-1 (what stays Python):** Basilisk, and the code that sets up a
  run through Basilisk's Python interface. **Why:** Basilisk's developers
  support that way. A second way in C++ would be ours alone to prove.
- **CPP-2 (Basilisk in its own process):** the C++ window starts
  `python -m spacemissionstudio.engine_host` and talks to it through
  pipes. **Why:** in one process, a run and the window share Python's
  interpreter lock, the main cause of the lag (RESP-1). In two they share
  nothing. A crash in a run does not end the window, and each side can
  have its own compiler. The numbers cross as raw doubles, so they stay
  the same bit for bit. The process keeps the window's pipe apart from its
  standard input: on Windows a library that loads would wait on that pipe.
- **CPP-3 (calculations without Qt, behind a C interface):** `core/` is
  standard C++20. Today's Python app calls it with `ctypes`, which lets
  go of the interpreter lock during the call. **Why:** the app gets each
  faster calculation at once, not at the end of the rebuild. A C interface
  depends on no compiler and no Python version, and needs no new package.
- **CPP-4 (C++ views inside today's window):** a C++ widget can be a page
  of today's PySide6 window. The window's address goes in and the widget's
  address comes out, and `shiboken6` wraps it. **Why:** the app can change
  area by area and stay ready for a release. Both sides must use the same
  Qt and the same kind of compiler. On Windows this needs the bundle that
  is built with GCC.
- **CPP-5 (GCC only):** Linux and Windows build with GCC, on Windows
  from MSYS2's UCRT64. CMake refuses Visual C++. CI follows every DLL the
  program loads and fails at a Microsoft runtime file. **Why:** the
  owner's rule. Until the Basilisk built with GCC is on `develop`, the
  Windows test in CI starts Basilisk from its usual wheel, in the other
  process. Nothing of that is shipped.
- **CPP-6 (Qt modules):** Qt Core, Gui and Widgets only, under the LGPL.
  The plots are drawn with `QPainter`. **Why:** Qt Graphs and Qt Quick 3D
  are GPL only for open-source use. A package with them would have to be
  GPL as a whole. Lines are drawn as separate segments. Qt's
  own thick line of a dense series took 1.7 s per repaint of three
  million samples, the segments take 0.04 s.
