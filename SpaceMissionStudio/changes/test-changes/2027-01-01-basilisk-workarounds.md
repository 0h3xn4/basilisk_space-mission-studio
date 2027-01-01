## The workarounds that Basilisk 2.13.0 no longer needs (2027-01-01, B213-12 to B213-14)

| Test | Was | Is | Why |
|---|---|---|---|
| `test_planet_rotation.py` | Checks of the app's mid-step orientation: the rotation of a spinning frame, the repair of a stretched matrix, the untouched SPICE message | A two-body day against Kepler at several steps, and that the gravity model reads the same SPICE message as the other models | Basilisk turns the planet (B213-12) |
| `test_prince_dormand.py` | dp87 within 0.5 m of Kepler at 600 s and 1800 s, rkf78 over 1 km off at 1800 s; only dp87 had the exact mid-step orientation; the app's rotation of a spinning frame | dp87 within 0.02 m, rkf78 between 1 m and 20 m off. The two checks of the app's orientation are gone | The same |
| `test_scenario_checks.py` | The warning about a long step gave 11 m at 300 s and 8.6 km at 1800 s | The newly measured distances | The same |
| `test_gravity_field.py`, `test_task_rates.py`, `test_pipeline.py`, `test_build_journal.py`, `test_deep_trace.py`, `gui/test_deep_trace_gui.py`, `test_cli.py`, `test_script_export.py`, `test_no_python_in_timed_paths.py` | Named the modules `midStepOrientation_*` and `geodeticProxy_*` | Name the modules that a run has now | The modules are gone |
| `test_geodesy.py` | The stand-in position had the geodetic altitude and latitude on a sphere | Basilisk's atmosphere, with the radii of `use_wgs84`, gives the density at the geodetic altitude | B213-13 |
| `test_offline.py` | Importing Basilisk through the app made no connection to another computer, and the proxy settings came back; two copies of the guard did not call each other | Importing it tries no connection and no name lookup at all | B213-14. The guard is gone, and its two own tests with it |
| `test_network.py` | The audit of network code allowed `_offline.py` | It no longer does | The same |
| `cpp/tests/test_native_step_modules.py` | The C++ and the Python version of the mid-step orientation and the stand-in position agree | Those of the module for the axes of a gravity field agree | B213-12, B213-13 |
| `cpp/tests/test_native_modules.py` | Places for the Jacchia-Roberts model on a sphere; 142 densities above 0 | Places at geodetic heights; every density below 2000 km is above 0 | The model calculates the geodetic altitude itself. Near 2500 km its density can round to 0 |
| `test_golden_outputs.py` | – | The golden files are written again | `docs/changes.md`, 2027-01-01 |
| `test_template_claims.py`, template 37 | 1 of 30 cases loses more than 19 m, with a bound of 0.12 | 2 of 30 cases, with a bound of 0.17, as the text of the template says now | The same seed draws other drag coefficients and masses, because a run has fewer modules |
| `cpp/tests/test_ground_link_run.py`, `cpp/tests/test_cfs_run.py` | Without the C++ modules, a step had more than 100 calls of Python | More than 50 | Two Python modules are gone, so a step has 57 calls. The check only shows that the count works |
