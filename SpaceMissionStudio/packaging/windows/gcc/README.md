# The Windows stack, built with GCC

The Windows version of SpaceMissionStudio holds no file of Microsoft's
Visual C++ runtime (decision WIN-3; the owner, 2026-12-26: nothing
proprietary). The packages that PyPI offers for Windows are Visual C++
builds and need that runtime. So this folder builds the same packages,
at the same versions, with GCC.

| Part | Where it comes from |
|---|---|
| Python, Qt, Qt for Python, OpenBLAS and the small libraries | MSYS2's UCRT64 packages, each file pinned with its SHA-256 (`packages.lock`) |
| Basilisk, MuJoCo, CSPICE | their own source releases (`build_basilisk.sh`), without a change to Basilisk |
| NumPy, pandas, Matplotlib, Pillow, protobuf, pyerfa, sgp4 and others | their source releases on PyPI, with the digests in `../../constraints-hashes.txt` (`build_wheels.sh`) |

`../../windows_stack.py` collects the parts in one folder, follows every
DLL to its end, and stops on a Microsoft runtime file or a library that
is under the GPL alone. `../../bundle_python.py` starts from the archive
of that folder, at a pinned SHA-256.

The app still needs Windows 10 or 11. Files that are a part of Windows
itself, such as `kernel32.dll` and `ucrtbase.dll`, are not in the stack.

## Differences from the official packages

- NumPy has one small patch (`numpy.patch`, decision WIN-7). It takes
  NumPy's own complex functions in place of those of mingw-w64, which
  lose precision near some points. NumPy does the same with Visual C++.
  It also leaves out the warning that a GCC build for Windows is
  experimental. The workflow runs NumPy's own tests on each build and
  stops on a failure that `known-test-failures.txt` does not explain.
- Basilisk's two experimental Rust example modules are left out. The app
  does not use them.
- Pillow has no AVIF, JPEG 2000, TIFF, Raqm and libimagequant parts. The
  app does not use them.
- Qt and Qt for Python are the versions that MSYS2 has, not the pinned
  ones of the Linux version.

## Change a version

1. Change the pin in `../../constraints.txt`, and run
   `../../hash_constraints.py`. For a newer Qt, GCC or Python, start the
   workflow "SpaceMissionStudio Windows stack" by hand with "update".
2. Copy the package list at the end of the log to `packages.lock`.
3. Push. The workflow builds the stack, runs NumPy's and pandas' own
   tests, and tries the stack alone.
4. Read the licence of each new library, and add it to
   `../../legal/msys2.json`.
5. Put a new tag in `release.txt`. When all the tests pass, the workflow
   publishes the archive and the sources of its LGPL libraries as a
   prerelease with this tag.
6. Put the archive's address and SHA-256 in `PYTHON_BUILDS` in
   `../../bundle_python.py`.
