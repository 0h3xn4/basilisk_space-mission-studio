### Changed

- **An OEM or CSV exported from a run older than the editor says so**
  (decision DEC-11546, audit HF-05 (b)). The first COMMENT line of the
  OEM and the first `# ` line of each CSV read "STALE: the scenario in
  the editor was changed after this run", as the image footer already
  did. Exports from the command line and the API do not change.
