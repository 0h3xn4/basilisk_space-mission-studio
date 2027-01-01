# Scripts

Tools for developers. You do not need them to use the app. Run them from
the `SpaceMissionStudio` folder, for example `python scripts/sync_help.py`.
The first lines of each script tell how to use it.

## Write a generated file again

The [developer guide](../docs/developer/README.md#4-generated-files-regenerate-never-edit)
tells when to run each one.

| Script | It writes |
|---|---|
| [`sync_help.py`](sync_help.py) | The copy of the User Manual in the app |
| [`_generate_templates.py`](_generate_templates.py) (with the other `_template_*.py`) | The templates |
| [`build_field_help.py`](build_field_help.py), [`build_field_usage.py`](build_field_usage.py) | The help of the scenario fields |
| [`build_config_defaults.py`](build_config_defaults.py) | The list of the parameters and their defaults |
| [`build_pdf_docs.py`](build_pdf_docs.py) | The PDF editions (`pdf/` holds their style) |
| [`build_app_icon_files.py`](build_app_icon_files.py) | The app icon for the documents |
| [`build_satellite_gallery.py`](build_satellite_gallery.py) | The pictures and facts of the satellite gallery (`spacemissionstudio/scenarios/satellites/`) |
| [`update_golden_outputs.py`](update_golden_outputs.py) | The stored outputs of the templates |
| [`make_export_references.py`](make_export_references.py) | The stored exports of the GUI |
| [`capture_screenshots.py`](capture_screenshots.py) | The pictures in `docs/images/` |
| [`capture_ui_screens.py`](capture_ui_screens.py), [`capture_ux_audit.py`](capture_ux_audit.py), [`capture_help_window.py`](capture_help_window.py) | Pictures of the full interface, for a review |

## Prepare data that comes with the app

| Script | It writes |
|---|---|
| [`build_gravity_data.py`](build_gravity_data.py) | The gravity fields of the Moon and the planets |
| [`build_radiation_data.py`](build_radiation_data.py), [`build_shielding_data.py`](build_shielding_data.py) | The radiation maps and the dose tables |
| [`prepare_mission_view_textures.py`](prepare_mission_view_textures.py), [`build_three_bundle.py`](build_three_bundle.py) | The pictures and the 3D library of the 3D View |
| [`vendor_basilisk_fsw.py`](vendor_basilisk_fsw.py) | The Basilisk sources that the flight-software export needs |

## Check and measure

| Script | What it does |
|---|---|
| [`check_writing.py`](check_writing.py) | Checks a document against the [writing style](../docs/developer/writing-style.md) |
| [`check_signoff.py`](check_signoff.py) | Checks the `Signed-off-by:` lines of a pull request |
| [`network_audit.py`](network_audit.py) | Watches every network call of a session |
| `measure_*.py` | Measure the response times of the interface |
| [`fil_compiler_spike.py`](fil_compiler_spike.py) | Measures the C compiler that comes with the app |

## Used by CI

| Script | What it does |
|---|---|
| [`install_qt_runtime.sh`](install_qt_runtime.sh) | Installs the system libraries of Qt on Linux |
| [`retry_download.py`](retry_download.py), [`ci_reference_data.py`](ci_reference_data.py) | Get the reference data, with retries and a cache |
| [`test_durations.py`](test_durations.py) | Shares the tests over the CI computers |
| [`ci_test_watch.py`](ci_test_watch.py) | Names and stops a Linux test worker that runs out of memory or hangs |
| [`print_core_backtraces.sh`](print_core_backtraces.sh), [`print_native_stacks.ps1`](print_native_stacks.ps1), [`windows_crash_evidence.ps1`](windows_crash_evidence.ps1) | Show where a test process crashed |

---

**Next:** [Developer guide](../docs/developer/README.md) ·
[Contributing](../CONTRIBUTING.md)
