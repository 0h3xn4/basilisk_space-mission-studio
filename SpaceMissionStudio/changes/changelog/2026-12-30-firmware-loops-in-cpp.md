### Changed

- **A test of device firmware is quicker, and its timing is that of the
  firmware.** The loops of the benches and of the closed loop are in C++. A
  step of the wheel bench takes 0.04 ms, before 0.42 ms. The round trip in the
  report now has little of the app's own time in it. The results are the same.
