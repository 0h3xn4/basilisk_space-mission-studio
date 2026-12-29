## Imaging radar (2026-12-29)

- `tests/test_payload_radar.py` (new): the radar against the published
  values of TerraSAR-X and Sentinel-1, the published broadening of two
  windows, each echo against each pulse, the version of the section, the
  heat, and a run against the design case.
- `tests/gui/test_payload_editor.py`: the menu of **Add**, and the form of a
  radar. The tests that pressed **Add** now choose the camera there.
- `tests/gui/test_field_editability.py`: the fields of a radar in both
  modes. `tests/test_template_claims.py`: the claims of template 55 about
  its radar. `tests/data/scenario_hashes.json`: the new payload in 55.
