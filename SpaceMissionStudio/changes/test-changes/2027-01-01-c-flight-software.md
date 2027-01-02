## The flight software in C and template 58 (2027-01-01, CFT-1 to CFT-5)

| Test | Was | Is | Why |
|---|---|---|---|
| `tests/test_fil_starter.py`, `tests/gui/test_firmware_wizard.py` | The control law was the second choice, the wheels came after it | One place later: the complete flight software is the second choice | CFT-2 |
| `tests/gui/test_home.py`, `tests/test_monte_carlo_statistics.py`, `tests/test_schema_fields.py` | 57 templates (56 with a dry mass) | 58 (57) | Template 58 |
| `tests/gui/test_cfs_from_an_empty_scenario.py` | Had the helpers that type a scenario | Takes them from `tests/typed_scenario.py`; what it checks is the same | The test of template 58 uses them too |
| `tests/golden_capture.py` | – | Template 58 is compared by shape on another standard library, as template 07, whose satellite and navigation errors it has | The random numbers differ between the libraries |
| `tests/test_flight_software_in_c.py`, `tests/gui/test_flight_software_from_an_empty_scenario.py` | – | New: the sensors of a program, the C files, the flight of template 58 against the simulation's truth, and template 58 typed into an empty scenario | CFT-1 to CFT-5 |
| `cpp/tests/test_sil_exchange.py`, `.github/workflows/spacemissionstudio-cpp.yml` | – | New: a program that reads sensors, with faults on them, gives the same flight, traces and packets with the exchange in C++ (which the installers have) and in Python; the tests of template 58 also run with the one in C++ | CFT-1 |
| `tests/test_series_names.py`, `tests/test_script_export.py`, `cpp/tests/ground_link_runs.py` | Shorten a template's duration | Also take out the pass or fail criteria whose time is past the new end (`cut_to_duration`), else template 58 is refused | CFT-5 |
