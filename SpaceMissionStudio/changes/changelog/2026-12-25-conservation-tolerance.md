### Changed

- **A two-body run with rkf45, rkf78 or dp87 now warns at an energy or
  angular momentum drift above 1e-6, not 1 %** (decision DEC-11445). A
  drift of 1e-6 is about 14 m of semi-major axis at 7000 km. No template
  warns: they drift 1e-12 or less. Runs with euler or rk2 keep 1 %, from
  the new parameter `dynamics.conservation_tolerance_fixed_step`. A drift
  below 0.1 % now reads as a number, such as 2.0e-06, not 0.0%.
