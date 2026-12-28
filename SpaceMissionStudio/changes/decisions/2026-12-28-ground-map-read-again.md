## MAP-1: the ground map does not keep a failed read of the Earth picture (2026-12-28)

The map's worker kept every read of `earth_day_2k.jpg` and
`earth_day_4k.jpg` in its cache, a failed read too. It also kept the
base image made without the picture. One failed read thus left the map
without the Earth until the app restarted. ICON-1 fixed the same pattern
in the app icon.

- `_texture` reads with `QImageReader`. On a failure it logs the path and
  `errorString()`, and it keeps nothing.
- `render_map` keeps a base image only when the picture is on it. The
  next paint then reads the picture again.
- A missing image plugin (QAPP-1) still fails every read; the log line
  then names it. Not seen in the app: this is a fix by code reading.
