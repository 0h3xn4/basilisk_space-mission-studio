## The C++ parts on Windows (WIN-9, 2026-12-27)

- **WIN-9 (same compiler, same Qt):** `packaging/build_core.sh` builds the
  five C++ libraries for Windows too, with the MSYS2 packages of
  `packages.lock`. So they have the compiler and the Qt of the bundled
  Python. `bundle_python.py --native` puts them into the app before its
  checks. Each library must load in the bundled Python, or the build stops.
  **Why:** the app only writes a log line for a library that does not fit.
  Users would then get the slow pages, and nobody would see why.
- The setup of a published release gets the C++ code of that release's tag,
  not the newer one of `develop`.
- **The 3D views have no replacement without OpenGL 3.3.** They show what is
  missing. Mesa's OpenGL draws in the processor, and would solve this. It is
  not in the setup, because it brings LLVM, a library of more than 100 MB.
  CI uses it to test the views, because its Windows runner has no graphics
  card.
