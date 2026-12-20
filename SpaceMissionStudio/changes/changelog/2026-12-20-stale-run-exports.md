### Changed

- **An OEM or CSV exported from a run older than the editor says so**
  (decision DEC-11546, audit HF-05 (b)). Its first comment line reads
  "STALE: the scenario in the editor was changed after this run", as
  the image footer already did. This is the first COMMENT line of an
  OEM and the first `# ` line of a CSV. Exports from the command line
  and the API do not change.
