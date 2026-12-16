### Added

- **Number fields read a typed unit** (model editor review ME-01).
  `12 mm` typed into a field in metres was taken as 12 m, because the
  field refused the keys " mm" one by one without a sign. Now every
  number field converts a unit typed after the number to its own unit
  and shows the value in that unit: `12 mm` is 0.012 m, `3 ft` is
  0.9144 m, `1 rad` is about 57.3°, `300 K` is 26.85 °C, `1.5 min` is
  90000 ms. A unit of another quantity (`12 kg` in a length) or an
  unknown unit is kept as typed, the field keeps its value from before
  and is marked as an error that says which units it takes, and
  Problems lists it. `6,928` is still refused (HF-04). Files and results
  are unchanged.
