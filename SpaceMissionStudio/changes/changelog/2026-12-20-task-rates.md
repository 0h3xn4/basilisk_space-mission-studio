### Added

- **The environment and the attitude flight software can run at rates of
  their own** (scenario schema 17). Scenario › Environment has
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
