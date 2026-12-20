## Stale mark in OEM and CSV exports (DEC-11546, 2026-12-20)

F7-8 put the STALE mark on exported images and in `provenance.json`.
It left out the CCSDS COMMENT lines. Those came from
`RunProvenance.summary_lines`, which knows nothing of the GUI.

- **DEC-11546 The STALE line leads the OEM's and each CSV's comments.**
  `ResultSet.stale_lines()` gives `engine.results.STALE_LINE` when the
  GUI marked the run older than the editor
  (`scenario_matches_editor` False), else nothing.
  `ccsds_odm.oem_from_result` puts it before the provenance lines, and
  `ResultSet.csv_comments` before the series lines. The image footer
  reads the same constant.

  **Why:** an OEM or a CSV sent alone is easily taken for the current
  design, and the image footer does not travel with it. The command
  line and the API never set the mark, so their files are as before.
- The OPM and OMM of the starting states get no line. They are written
  from the editor's scenario, not from a run, so they cannot be stale.
