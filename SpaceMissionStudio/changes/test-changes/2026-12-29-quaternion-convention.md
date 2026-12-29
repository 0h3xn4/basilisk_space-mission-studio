## Quaternions as Markley and Crassidis write them; the Sun sensors' switch (2026-12-29)

| Test | Change | Why |
|---|---|---|
| `cpp/tests/test_view3d.cpp` `theQuaternionIsRightWhateverPartIsLargest`, `theSheetsSayWhatTheFrameShows`, `theBodyRateIsFromInertialAxesWhateverTheReference`, `aLiveRunSaysWhenItsBodyRateComes` | the scalar part is the last one, named "q4 (scalar)"; one more row, the heading with the convention | VAL-7 |
| `cpp/tests/test_native_view3d.py` `test_the_values_are_the_run_s_own_elements_and_attitude` and the template 03 test | the same names and order, still compared with Basilisk's `C2EP` | VAL-7 |
| `cpp/tests/test_view3d.cpp` `theQuaternionGivesTheAttitudeMatrixOfMarkleyAndCrassidis` | new | VAL-7 |
| `tests/gui/test_quaternion_order.py` | new: plots, readout, Compare, Output, the calculation, and a CSV that keeps its order | VAL-7 |
| `cpp/tests/test_view3d.cpp` `theSunSensorsHaveASwitchOfTheirOwn`, `tests/gui/test_mission_view.py` `test_the_sun_sensors_cones_are_hidden_until_they_are_switched_on` | new | VAL-8 |
