## The modules of each step in C++ (2026-12-30)

- New `cpp/tests/test_native_step_modules.py`: each module in C++ against its
  Python version, on random states. It also compares four whole runs with and
  without the extension, and checks that no step calls Python. It
  needs a build of `cpp/step_modules`, which the workflow "SpaceMissionStudio
  C++" makes on Linux and on Windows.
- `tests/test_windows_stack.py`, `tests/test_licences_tool.py`: the tests of
  the ground link's folder in the setup run for each extension of Basilisk.
  New: an extension that the bundled app cannot use stops the build.
- `tests/test_build_journal.py`: the Python versions of three modules hold a
  setting twice, once under the name of the C++ one. The test looks for one
  journal entry for both.
- `cpp/tests/test_ground_link_run.py`, `cpp/tests/test_cfs_run.py`: the count
  of Python calls expects the app's own modules in Python only where the run
  has no `cpp/step_modules`.
- The C++ workflow on Windows installs the OpenGL of the 3D tests after an
  earlier failure too. Without it, one failed test made 21 others fail.
