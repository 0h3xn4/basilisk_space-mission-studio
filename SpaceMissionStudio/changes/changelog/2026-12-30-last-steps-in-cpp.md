### Changed

- **All steps of a run are in C++.** New in C++ are the pointing modes,
  detumbling, solar array drives, shadows, the forces on facets and the
  Jacchia-Roberts atmosphere. Sloshing, power modes, operations plans, sensor
  noise, and optical and landmark navigation are too. The results stay the
  same: two examples change in the twelfth digit.
- **Python still works in a step in five cases.** These are your own plugins,
  overrides from a file, the live view, a debug run and solar cells that age.
- The interface document of exported flight software lists the parts that stay
  in the simulation without "Python" in their names.
