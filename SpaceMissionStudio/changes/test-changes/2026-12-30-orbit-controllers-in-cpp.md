## The orbit controllers in C++ (2026-12-30)

- New `cpp/tests/test_native_orbit_control.py`: 14 whole runs with each
  controller in C++ and in Python, with short pulses, an empty tank, new
  targets and each control law. Results and the decisions of a debug run are
  compared. It also checks that no step calls Python.
- `tests/test_formation_keeping_regression.py`: one check takes the smallest
  impulse from the thruster's shortest pulse, because the C++ thruster has no
  function for it.
