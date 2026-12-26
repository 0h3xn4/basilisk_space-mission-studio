### Added

- **Goal seek and named parameters in the thermal analysis** (thermal
  review R12, decisions GS-01 to GS-06). **Studies › Goal** finds the
  value of a parameter at which a node's highest, lowest or mean
  temperature reaches a target. An example is the radiator emissivity
  that holds the battery at 30 °C in the hot case.
  `spacemissionstudio thermal --seek PATH=LOW,HIGH --goal NODE:max=30`
  does the same.

  The thermal model can name parameters that set several fields at
  once, and a face entry can scale its radiating area (**Area ×**).
  Both make the file use thermal section version 9, which 2.30 and
  earlier cannot open.
