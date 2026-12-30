## Templates and examples recreatable from a blank scenario (2026-12-30)

- `tests/gui/test_template_recreatability.py`: brings in the scenarios that the
  example scripts build (`build_a_scenario.py`, with and without `--hardware`,
  and `hohmann_transfer.py --j2`) beside the 55 templates, and adds three
  tests (decision TRC-2):
  - `test_a_new_spacecraft_offers_every_section_a_template_gives`, in orbit
    only and in full attitude: a spacecraft that Add puts into a blank scenario
    has a field, or a tick, for each section that a template or an example
    gives a spacecraft in that mode. Three sections have pages of their own and
    are named with their page.
  - `test_add_offers_every_kind_a_template_uses`: the Add menus of a blank
    scenario offer every kind of sensor, actuator, 3D part, payload and
    Mission Sequence step that a template or an example uses. It fails when
    the Panel shape is taken out of the 3D model editor's Add menu.
  - `test_every_parameter_a_template_gives_has_a_row`: each key of a device's
    `params`, of `fsw_params` and of `control_params` is a row of its form,
    whether or not the form keeps an Advanced JSON box.
- `.github/workflows/spacemissionstudio-cpp.yml`: the job "Linux, the C++ pages
  in today's window" runs this file too, so the tests hold with the forms
  written in C++ as well as with the Python ones.

No test was removed or made weaker.
