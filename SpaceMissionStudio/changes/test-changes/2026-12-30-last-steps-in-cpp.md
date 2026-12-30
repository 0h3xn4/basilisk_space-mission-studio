## The remaining modules of a step in C++ (2026-12-30)

- New `cpp/tests/test_native_modules.py`: each of these modules in C++ against
  its Python version, on random messages. A second test overrides every number
  of each module and compares again.
- `cpp/tests/test_native_orbit_control.py`: two more runs, with value overrides
  of a formation's controller.
- `tests/test_disturbance_torques.py`: the check with stand-in messages uses the
  Python version of the recorder, because a C++ module reads real messages.
- `tests/test_monte_carlo.py`: a negative factor of the air density is still
  refused. The C++ module writes the reason to the log, so the test looks for
  it there too.
