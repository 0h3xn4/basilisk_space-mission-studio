### Added

- **The dynamics model on the Environment page** (Scenario ›
  Environment). **Relative tolerance** and **Absolute tolerance** under
  the integrator show the tolerances in effect and, when the scenario
  names a project configuration file, write a value typed into it. A
  new **Force model** part lists each force per spacecraft with its
  model as set and a **Go to** its field, and **Not modelled** lists the
  forces switched off and what no run models (relativity, tides, albedo
  and infrared pressure on the orbit, thermal re-radiation, winds).
  Explain's Simulation section shows the same force table and list
  (backlog slices TR-R4-01 to TR-R4-03).

### Fixed

- **A small number written into a project configuration file reads back
  as a number.** The app wrote 1e-11 as `1e-11`, which the YAML reader
  takes as text, so setting such a value (or uncommenting a tolerance
  line of the defaults file) made the file unreadable. It now writes
  `1.0e-11`; `config/defaults.yaml` shows the four tolerances that way.
