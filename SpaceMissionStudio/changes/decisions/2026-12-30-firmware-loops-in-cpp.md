## 2026-12-30: The firmware loops in C++ (cFS plan 13.3, step C)

- **CFS-80. The exchange with a device's firmware and the plants of its step
  are C++.** They are in `cpp/firmware`, in the extension of the ground link,
  and use the session of `cpp/sil` (decisions NP-1, CFS-45 and STEP-13).
  `fil/native.py` sets a run up before its first step and reads its record at
  the end.
  - One module of the task for each: the wheel bench, the bench of the torque
    rods, the bench of the thrusters, and the wheels of the closed loop.
    `test_a_step_has_no_python` counts the functions of Python.
  - What a step needs is worked out before the run: the profile, the noise of
    the current sensors and the steps in which each fault acts. The noise has
    the same random numbers in the same order.
  - The sun sensors, the magnetometer, the IMU and the star tracker do not
    react to the firmware. Their Basilisk run comes first, then one call in
    C++ has all steps of the exchange.
  - **The power bus, the heaters and the data store keep their plant in
    Python.** Only their exchange is in C++. They use Basilisk's storage units
    and the app's thermal solver through Python, and they depend on simulated
    time only (decision NP-2, "in doubt"). This is less than the plan has in
    13.3, step C.
  - The Python version stays for an installation without the extension. A
    test compares both in the library's cases of each device, bit for bit on
    Linux. For the three plants above it has the three shortest cases.
  - The pointing error of the closed loop is the one series that can differ
    in its last digit, because NumPy adds three squares in another order.

  One step at 100 Hz, the reference firmware for wheels:

  | | In Python | In C++ |
  |---|---|---|
  | Wheel bench, the whole step | 0.42 ms | 0.04 ms |
  | Round trip in the report, median | 0.18 ms | 0.02 ms |
  | Closed loop with four wheels, the whole step | 2.1 ms | 1.0 ms |
  | The same scenario without firmware | 0.6 ms | 0.6 ms |
  | Wheel bench, beside a thread that computes in Python | 60 ms | 0.8 ms |
  | Closed loop, beside the same thread | 95 ms | 14 ms |
