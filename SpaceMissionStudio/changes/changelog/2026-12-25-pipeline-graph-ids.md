### Fixed

- **The pipeline kept every connection** (decision PG-1). Now and then
  `spacemissionstudio pipeline`, the Pipeline page and the run's
  `pipeline.json` left out a connection: in template 01, the SPICE
  ephemeris to the Earth's orientation. It depended on the memory layout
  of the computer, and the next build could show it again.
