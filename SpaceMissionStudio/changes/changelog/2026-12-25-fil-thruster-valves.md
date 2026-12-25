### Added

- **Firmware in the loop: test the code that drives the thruster
  valves.** New Firmware Test now offers the thruster valve interface
  for a spacecraft with one to eight thrusters. Your code turns each
  thruster's on-time command into the times its valve opens and closes
  within the step. The bench fires the thrusters through Basilisk's
  `thrusterDynamicEffector`, behind a valve with open and close delays,
  a pull-in voltage and a position switch. The cases THR-01 to THR-08
  check a pulse train's impulse and on-times under the minimum or over
  the period. They also check steady firing, a lost command and a bus
  drop, and THR-09 to THR-11 stick a valve or flip a bit.

