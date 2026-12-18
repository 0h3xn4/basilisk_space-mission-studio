### Added

- **Links between two terminals: crosslinks, downlinks and uplinks with
  Doppler.** A new **Links** page in the **Scenario** area joins two
  spacecraft, or a spacecraft and a ground station, with a radio of its
  own (frequency, power, antenna gains, noise temperature, data rate).
  After the run, each link has range, range rate, light time, Doppler
  shift and rate, in view, margin, link closed and data volume, as
  `link.<name>.*` series in the Plots catalog. The Earth blocks a
  crosslink below a grazing altitude that you set, and the Moon or
  another third body can block it too. Scenario files go to schema
  version 12; every older file still opens.
- **Template 49 "Relay crosslinks and Doppler".** An imager sends its
  data through a relay in geostationary orbit to Berlin, talks to a twin
  on an S-band crosslink, and Berlin commands it directly.
