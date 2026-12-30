## Choosing and testing an attitude controller (2026-12-30)

- New: `tests/test_attitude_controllers.py`: the controller of a section, and
  another one in its place.
- New: `tests/test_controller_test.py`: the figures, the start attitude, and
  a fast loop against the second-order response. A run with the recorder
  has the same results as one without it.
- New: `tests/gui/test_controller_choice.py`: the group in the form, and the
  page.
- `tests/gui/test_template_recreatability.py`: the controller of each
  template can be set with the fields of the Attitude page.
- `tests/test_template_claims.py`: the figures of template 57.
- `tests/gui/test_attitude_workspace.py`: the Attitude area has one page
  more. `tests/gui/test_home.py`: 56 templates.
- `tests/gui/test_copy_as_script.py`: the copied program of the controller
  test gives the page's figures.
