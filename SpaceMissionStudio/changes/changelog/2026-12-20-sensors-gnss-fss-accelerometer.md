### Added

- **Three more sensors: a GNSS receiver, a fine sun sensor and an
  accelerometer** (scenario schema 18; 42 review I42-07). Add them on
  the spacecraft's **Sensors and actuators** page. The GNSS receiver
  gives the position and velocity with noise at its own fix rate (1 Hz
  by default), and no fix above an altitude you set or while its
  antenna points too far from the zenith. The fine sun sensor gives two
  Sun angles inside its field of view, empty in eclipse or outside it.
  The accelerometer gives the acceleration that is not gravity (drag,
  thrust, solar pressure). Each has catalogue devices (SSTL SGR-Axio,
  Beyond Gravity NavRIX PinPoint, Solar MEMS SSOC-D60, Jena-Optronik
  fine sun sensor, Safran MS1002). New series:
  `<sc>.sensor.<name>.position`, `.velocity`, `.valid`, `<sc>.sensor.<name>`
  (`alpha`, `beta`) and `.accel`.
- **Star tracker blinding inside the loop** (42 review I42-08). With
  **Drift while blinded** set in the navigation error group
  (`navigation_error.blinded_drift_deg_h`), the attitude that the flight
  software reads drifts at the gyros' rate while every star tracker with
  exclusion angles is blinded, and is corrected when one sees stars
  again. The spacecraft then points by the drifted attitude. New series
  `<sc>.navigation_error.all_trackers_blinded` and `.blinding_drift`.
  Existing scenarios give the same results; files with the new sensors
  or the drift open only in this version and later.
