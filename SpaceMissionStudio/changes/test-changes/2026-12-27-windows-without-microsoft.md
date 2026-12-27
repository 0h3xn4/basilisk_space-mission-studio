## The Windows version without Microsoft's runtime files (WIN-3 to WIN-8, 2026-12-27)

- New: `tests/test_windows_stack.py`. It checks the reader of a program's
  imports, the search for Microsoft files, the choice of libraries and the
  pins of the Windows build, and that `install.ps1` installs the same
  Basilisk requirement as the setup program.
- New in `tests/test_licences_tool.py`: each Windows library has an allowed
  licence; GCC's exception does not allow the GPL alone; a library without
  an entry fails the gate; the sources to offer are those of the LGPL
  libraries.
- `tests/test_hashed_installs.py` and `tests/test_bundle_build.py` expect
  the new Windows folders (`bin/python.exe`,
  `lib/python3.14/site-packages`).
- Removed from `tests/test_hashed_installs.py`:
  `test_the_licence_gate_knows_every_file_of_the_windows_python`. It
  listed the files of the earlier Windows Python.
- `test_the_release_constraints_pin_every_dependency_the_installers_use` no
  longer looks for `constraints.txt` in `install.ps1`, which reads
  `constraints-hashes.txt` only.
- `tests/test_fil_compilers.py`: the tests of the search for Visual Studio
  are removed with it (decision WIN-6). New: the Windows order without it,
  and the finding when `cl.exe` was the choice. The tests of the `/` flags
  now use `clang-cl`.
- `tests/golden_capture.py` gives a GCC build for Windows its own name
  (`mingw`). Its sensor noise is not compared with the records of Linux,
  as before with Visual C++.
- `tests/golden_capture.py` holds template 51 to 5e-4 of scale, not 1e-5,
  on another platform than the one of the records. Its torque rods solve an
  ill-conditioned system, as those of templates 23 and 34 do. On one Windows
  machine it moved by 4.57e-5 with OpenBLAS's kernels for AVX-512
  processors. It moved by 0 with those for Haswell, Sandy Bridge and Zen. On
  Linux its tolerance is unchanged.
- `tests/test_licences_tool.py`: Eigen's notice depends on the module
  `_spacecraft`, not on the name of a library.
- `tests/test_release_notes.py` expects the versions of the Windows
  Python and Qt.
- New in `tests/test_bundle_build.py`: the check of an installed app's
  results pairs each template with its record and names what has none.
