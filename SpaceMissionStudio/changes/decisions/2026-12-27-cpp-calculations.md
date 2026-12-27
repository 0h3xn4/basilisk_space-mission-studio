## Ray tracing and the thermal solver in C++ (CPP-7, 2026-12-27)

Today's app now runs its first two slow calculations in C++. They are the
ray casting of the 3D model and the time steps of the thermal solver. The
choice of the samples a long plot draws goes with them.

- **CPP-7 (C++ where the library is, numpy elsewhere):**
  `spacemissionstudio/native.py` loads `sms_core` from the package's folder
  `_native`, or from `SMS_CORE_LIBRARY`. The Linux package has it. An
  install from source, and the Windows setup until it is built with GCC, do
  not. There the numpy code runs, as before. A library that does not load
  gives a line in the log, and the app goes on.

  **Why:** the plain wheel stays one file for every system. Nobody needs a
  compiler to install it.
- **The same methods, the same results.** The C++ code has the steps and
  tolerances of the numpy code. Rays hit the same parts, and the distances
  differ by less than 1e-12 m. Temperatures differ by less than 1e-10 K, and the
  heaters switch at the same steps. The last digits differ because the
  sums run in another order.

  `cpp/tests/test_same_results.py` runs both codes side by side. CI also
  runs the thermal and the ray tests with the library.
- **One change inside a Newton step.** The linear solver stops at a
  relative residual of 1e-6, not 1e-11. Newton's own test, which is
  unchanged, ends the step. A network of 100 nodes or fewer keeps the
  inverse of its matrix as the preconditioner. It is made anew when the
  matrix has moved away from it.
- **What the library needs.** On Linux, the C and C++ libraries that Qt
  needs as well. `packaging/build_core.sh` stops when it needs a newer C
  library than the package promises. On Windows, GCC's own libraries are
  inside the file.
