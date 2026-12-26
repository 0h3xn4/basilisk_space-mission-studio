### Added

- **The environment and the attitude flight software can run at rates of
  their own** (scenario schema 23). Scenario › Environment has
  **Environment every** and **Flight software every**, both "Every step"
  by default. A longer rate, a whole number of dynamics steps, puts the
  eclipse, the atmosphere, the space weather, the wind, the magnetic
  field and the albedo, or the guidance, the attitude controller, the
  wheel and thruster commands, momentum management and the Sun
  estimator, in a task of their own that holds its values in between.
  A run is faster, and the flight software runs as on a real computer.
  Their series are recorded at their own rate. The flight-software
  export and SIL take the flight software's rate, the control margins
  analysis and the gains read-out use it as the sample time, and
  Explain lists a rate that is set (backlog slices TR-R4-04 to
  TR-R4-09). A scenario without rates saves, runs and exports exactly
  as before.
- **The gravity field can stop at an order below its degree.** Scenario
  › Environment has **Order** under **Degree/order**, "Same as degree"
  by default; order 0 keeps the zonal terms only (J2, J3, ...). Explain
  and the force table name it ("GGM03S, degree 10, order 0") (backlog
  slices TR-R4-10 and TR-R4-11).
- **Drag can use an atmosphere table of your own, or one constant
  density.** Scenario › Environment has **Your own table (a file)**
  under **Atmosphere table**, read from **Table file** (altitude [km],
  density [kg/m^3], optionally temperature [K]; the run records the
  file's hash), and the **Constant** atmosphere model with **Constant
  density**. The run, the lifetime estimate, Explain and the analysis
  records use them (backlog slices TR-R4-12 and TR-R4-13).
