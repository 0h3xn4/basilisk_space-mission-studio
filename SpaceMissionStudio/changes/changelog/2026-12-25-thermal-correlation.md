### Added

- **Correlation with measured temperatures** (thermal review R13,
  decisions CR-01 to CR-07). **Studies › Measured temperatures...**
  reads a CSV file of temperatures from a thermal vacuum test or from
  flight telemetry. **Compare** gives each column's mean, standard
  deviation, largest and RMS difference from the case shown. **Fit**
  finds the value of the parameter chosen above that brings the case
  closest to the measurements, and changes no file.
  `spacemissionstudio thermal --measured FILE --fit PATH=LOW,HIGH`
  does the same, with several parameters if you like.
