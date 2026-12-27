## A Windows version without Microsoft's runtime files (WIN-3 to WIN-8, 2026-12-27)

- **WIN-3 (built with GCC):** the Windows bundle starts from the project's
  own archive: Python, Qt, NumPy, pandas and Basilisk built with GCC
  (`packaging/windows/gcc/README.md`). The owner wants no proprietary
  file. PyPI's Windows packages need Microsoft's Visual C++ runtime.
  `bundle_python.py` stops when one of those files, or a program that
  needs one, is in the bundle. It replaces decision D10, which allowed
  the two runtime files.
- **WIN-4 (the same versions):** NumPy, pandas and Matplotlib are compiled
  at the pinned versions, because Basilisk 2.12.0 states an upper limit
  for each. Only Qt and Qt for Python have another version than on Linux.
- **WIN-5 (no library under the GPL alone):** MSYS2's Pillow and LibTIFF
  load two such libraries. The project compiles both without them. The
  build stops when one comes back.
- **WIN-6 (no search for Visual Studio; the owner, 2026-12-27):** the app
  no longer runs `vswhere.exe` and `vcvars64.bat` and does not build
  firmware with `cl.exe`. On Windows it takes `gcc`, `clang` or `clang-cl`
  from the `PATH`, in this order, then its own bundled compiler.
  `clang-cl` comes last because it needs the headers of a Visual Studio.
  When `cl.exe` was the choice in Settings, the app says that it cannot
  use it. This replaces the Windows part of FIL-1 and MSVC-1 to MSVC-4.
- **WIN-7 (NumPy with GCC on Windows):** NumPy's developers call this
  build experimental and expect crashes. So its own tests run on each
  build of the Windows parts. The first run found one real fault: the
  complex logarithm, root and inverse functions of mingw-w64 lose half of
  their digits near some points. `numpy.patch` takes NumPy's own versions,
  as NumPy does with Visual C++. The app uses none of these functions. The
  patch also removes the warning that NumPy would print at each start.
- **WIN-8 (a setup added to a published release):** the setup holds the
  wheel of that release, checked against its checksums, so no later app
  code is in it. Before it is attached, every template of the installed
  app is compared with the results that the tests of that release keep
  (`packaging/check_installed_results.py`).
