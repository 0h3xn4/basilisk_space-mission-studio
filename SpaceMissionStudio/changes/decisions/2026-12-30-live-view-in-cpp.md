## 2026-12-30: The live 3D view in C++ (cFS plan 13.3, step D)

- **CFS-79. The probe of the live view, its samples and its pace are C++.**
  They are in `cpp/step_modules/liveView.h` (decisions NP-1 and STEP-13). This
  replaces the sentence of STEP-14 on this probe.
  - The probe reads the numbers in the messages of the run by their address.
    It does not subscribe, so the graph of the run stays the same.
  - A sample is one row of numbers. `_sources` in `engine/live_view.py` has
    their order. For one more number, it needs one more entry there.
  - Cancel tells the samples to stop the wait. The probe does not ask Python.
  - The Python version stays for an installation without the extension, and
    gives the same samples, bit for bit. A test compares the two.
  - `cpp/link/fine_timer.cpp` is a file of its own now, because both
    extensions use it.

  The delay of a step of 20 ms at real time, 400 steps:

  | | Median | 99 % | Largest |
  |---|---|---|---|
  | In Python | 0.35 ms | 0.49 ms | 0.62 ms |
  | In C++ | 0.38 ms | 0.46 ms | 0.51 ms |
  | In Python, beside a thread that computes in Python | 5.2 ms | 10.6 ms | 15.8 ms |
  | In C++, beside the same thread | 0.33 ms | 5.6 ms | 11.1 ms |

  The last row is not zero. After the wait, the caller of the simulation
  needs Python's lock again.
