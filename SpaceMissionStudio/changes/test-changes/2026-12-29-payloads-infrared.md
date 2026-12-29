## Thermal infrared camera (2026-12-29)

- `tests/test_payload_infrared.py` (new): the camera against the published
  values of Landsat 8 TIRS and CIRC, Planck's law against its known sum, the
  saturation temperature put in as the scene, the cooler, and a run by day
  and night.
- `tests/gui/test_payload_editor.py`: a new payload of each kind has numbers
  and no note. `tests/gui/test_field_editability.py`: the fields for both
  kinds of detector. `tests/test_template_claims.py`: the claims of template
  55 about its infrared camera.
