# The C++ part

This folder holds the C++ code of SpaceMissionStudio. It grows step by step, and it replaces the Python code
that makes the app slow. Basilisk stays as it is. The decisions CPP-1 to CPP-12 say how the parts fit
together (`docs/DECISIONS.md`).

**What the app uses today:** the installers for Linux and Windows hold `sms_core`. The Python app runs its ray tracing and its
thermal solver there (`spacemissionstudio/native.py`, decision CPP-7). The orbital elements of a run's results
(decision FAST-2) and the rows of its CSV files (FAST-5) come from there too. An install from source uses the Python
code, with the same results. To use your own build, name it in `SMS_CORE_LIBRARY`.

They also hold `sms_plots`. It draws the plots of Results, Compare runs and the Monte Carlo
statistics (`spacemissionstudio/gui/native_plots.py`, decision CPP-8). Elsewhere a web page draws them.
`SMS_PLOTS_LIBRARY` names your own build.

`sms_view3d` draws **Results › 3D View** with OpenGL
(`spacemissionstudio/gui/native_view3d.py`, decision CPP-9). It also draws the 3D view of the model editor and of
the thermal pages (`spacemissionstudio/gui/native_model_view.py`, decision CPP-10). `SMS_VIEW3D_LIBRARY` names
your own build.
Close up, it draws the Earth from squares, and reads only those in sight (`view3d/globe.h`, decision GLB-1).
`scripts/prepare_mission_view_textures.py` makes them.

`sms_style` draws the app's look: buttons, fields, tables, tabs and menus
(`spacemissionstudio/gui/theme/native_style.py`, decision CPP-11). It reads the style sheet of `theme/qss.py`, so
the design stays in one place. Elsewhere Qt draws that sheet. `SMS_STYLE_LIBRARY` names your own build.

`sms_pages` has the pages that are written in C++ so far
(`spacemissionstudio/gui/native_pages.py`, decision CPP-12). Elsewhere the Python page shows.
`SMS_PAGES_LIBRARY` names your own build.
The window is in no installer yet.

`ground_link/` is an extension of Basilisk: the modules in C++ that make the packets of the ground link in a run
(`spacemissionstudio/ground_link/extension.py`, decision GL-28). `SMS_GROUND_LINK_LIBRARY` names the folder of your
own build. There is no version of it in Python (decision NP-1), so an install from source has no ground link.

The modules of `cfs/` are in the same extension: they put a run on the Software Bus of NASA cFS
(`spacemissionstudio/cfs/session.py`, decision CFS-20). `sil/` is there too: the exchange with a flight software
program, step by step (`spacemissionstudio/sil/native.py`, decision CFS-45). An install without it uses the Python
exchange (`sil/bridge.py`), with the same results. `firmware/` is there too: the exchange with a device's firmware,
its benches and the wheels of the closed loop (`spacemissionstudio/fil/native.py`, decision CFS-80).

`step_modules/` is an extension of Basilisk too: the app's own modules that work in each step of a run
(`spacemissionstudio/engine/step_modules.py`, decision STEP-1). `SMS_STEP_MODULES_LIBRARY` names the folder of your
own build. An install without it uses the Python modules, which give the same numbers and need more time.
`SMS_STEP_MODULES_LIBRARY=none` does the same, to compare.

`controller/` is an extension of Basilisk too: a user's own attitude controller, a module in C
(`spacemissionstudio/engine/controller_extension.py`, decision CTL-7). Its source is in the Python package,
`spacemissionstudio/fsw_export/app_modules`, because the flight software export writes it into its projects.
`SMS_CONTROLLER_LIBRARY` names the folder of your own build. An install from source refuses a run with such a
controller until you build it. The same extension has the app's momentum management of the magnetic torque rods,
`rodMomentumManagement` (decision ROD-2). An install from source runs the same module in Python, and the two give
the same numbers.

| Folder | What it holds | Needs |
|---|---|---|
| `core/` | The calculations, and `sms_core`: the same as a library with a C interface, which today's Python app can call | Standard C++20 |
| `engine/` | The client of the Basilisk process (`spacemissionstudio/engine_host.py`) | Qt Core |
| `text/` | The numbers in the texts under the pointer, for the plots and the 3D views | Qt Core |
| `plots/` | The native plots, and `sms_plots`: the same for today's PySide6 window | Qt Widgets, Qt Svg |
| `view3d/` | The native 3D views of a run and of a model, and `sms_view3d`: the same for today's PySide6 window | Qt Widgets, OpenGL 3.3 |
| `style/` | The app's look, a `QStyle` that reads its style sheet, and `sms_style`: the same for today's PySide6 window | Qt Widgets, Qt Svg |
| `controls/` | Number fields that read units, choices, tables, readouts, and `Form`: the fields of a record, in one label column | Qt Widgets |
| `pages/` | The app's pages, each a `Form`, and `sms_pages`: the same for today's PySide6 window | Qt Widgets |
| `link/` | The packets of a link to another program, without Basilisk and without a socket | Standard C++20 |
| `ground_link/` | The ground link, with a build of its own | Basilisk's `bsk-sdk`, SWIG, NumPy, Python 3.14 |
| `step_modules/` | The app's modules that work in each step of a run, with a build of its own | The same |
| `controller/` | A user's own attitude controller and the momentum management of the torque rods, with a build of their own | The same |
| `cfs/` | The link to NASA cFS: `cfs_message.h` and `adapter.c` in C99 without Basilisk, and the modules of a run | C99; for the modules the same as `ground_link/` |
| `sil/` | The exchange with a flight software program: the socket or pipes, the frames, the faults, the residuals, the traces and the pace | C++20; for the module the same as `ground_link/` |
| `firmware/` | The loops with the firmware of a device: the exchange, the faults, the motor, the coils, the valves and the record | The same |
| `app/` | `sms-run-window`: opens a scenario, runs it, draws the results while it runs | Qt Widgets |
| `tests/` | The tests of all of these | Qt Test, a Python with SpaceMissionStudio and Basilisk |

## Basilisk runs in its own process

The window starts `python -m spacemissionstudio.engine_host` and talks to it through its standard input and
output. No network is used. The Python process sets a run up with Basilisk's own Python interface, as the app
does today. It sends the samples while the run goes on, and the full results at the end. The two processes
share no interpreter, so a long run cannot stop the window. If the window ends, the Basilisk process ends too.

`engine_host.py` describes the messages. A run gives the same numbers, bit for bit, as in today's app
(`tests/test_engine_host.py`).

## Build and test on Linux

You need GCC 13 or later, CMake 3.25 or later, Ninja and Qt 6.6 or later with its headers. For the test inside
PySide6, Qt must be the version PySide6 brings.

```bash
cmake -G Ninja -S cpp -B /tmp/sms-cpp        # add -DCMAKE_PREFIX_PATH=... for a Qt in its own folder
cmake --build /tmp/sms-cpp
export SMS_ENGINE_PYTHON=/path/to/python      # the one with SpaceMissionStudio and Basilisk
QT_QPA_PLATFORM=offscreen ctest --test-dir /tmp/sms-cpp --output-on-failure
SMS_CPP_BIN=/tmp/sms-cpp/bin python -m pytest cpp/tests/test_hosting.py
SMS_CORE_LIBRARY=/tmp/sms-cpp/bin/libsms_core.so python -m pytest cpp/tests/test_same_results.py
SMS_PLOTS_LIBRARY=/tmp/sms-cpp/bin/libsms_plots.so python -m pytest cpp/tests/test_native_plots.py
SMS_VIEW3D_LIBRARY=/tmp/sms-cpp/bin/libsms_view3d.so python -m pytest cpp/tests/test_native_view3d.py \
  cpp/tests/test_native_model_view.py
SMS_STYLE_LIBRARY=/tmp/sms-cpp/bin/libsms_style.so python -m pytest cpp/tests/test_native_style.py
SMS_PAGES_LIBRARY=/tmp/sms-cpp/bin/libsms_pages.so python -m pytest cpp/tests/test_native_pages.py
/tmp/sms-cpp/bin/sms-run-window               # try it
```

For the calculations alone, without Qt, add `-DSMS_WINDOW=OFF`. `packaging/build_core.sh` builds the
five libraries for the installers, with the Qt that `packaging/qt_for_cpp.sh` downloads, and the three
extensions of Basilisk.

The ground link alone, without Qt. The Python is the one that runs the app:

```bash
grep -E "^(bsk-sdk|numpy|swig)==" packaging/constraints-extension-hashes.txt > /tmp/tools.txt
python -m pip install --require-hashes --only-binary :all: --no-deps --target /tmp/tools -r /tmp/tools.txt
PYTHONPATH=/tmp/tools cmake -G Ninja -S cpp/ground_link -B /tmp/link -DPython3_EXECUTABLE="$(command -v python)"
PYTHONPATH=/tmp/tools cmake --build /tmp/link
SMS_GROUND_LINK_LIBRARY=/tmp/link/ground_link python -m pytest cpp/tests/test_native_ground_link.py cpp/tests/test_cfs_run.py \
  cpp/tests/test_sil_exchange.py cpp/tests/test_native_firmware.py
```

The tests with the real cFS need a built one. The script clones it from its own project (a few minutes):

```bash
cpp/tests/build_cfs.sh /tmp/cFS
sudo sysctl -w fs.mqueue.msg_max=1000
SMS_GROUND_LINK_LIBRARY=/tmp/link/ground_link SMS_CFS=/tmp/cFS/build-native_std/exe/cpu1 \
  python -m pytest cpp/tests/test_cfs_real.py
```

The modules of each step, with the same tools:

```bash
PYTHONPATH=/tmp/tools cmake -G Ninja -S cpp/step_modules -B /tmp/steps -DPython3_EXECUTABLE="$(command -v python)"
PYTHONPATH=/tmp/tools cmake --build /tmp/steps
SMS_STEP_MODULES_LIBRARY=/tmp/steps/step_modules python -m pytest cpp/tests/test_native_step_modules.py \
  cpp/tests/test_native_orbit_control.py cpp/tests/test_native_modules.py cpp/tests/test_native_live_view.py
```

The user's own controller is built in the same way, with the same tools:

```bash
PYTHONPATH=/tmp/tools cmake -G Ninja -S cpp/controller -B /tmp/controller -DPython3_EXECUTABLE="$(command -v python)"
PYTHONPATH=/tmp/tools cmake --build /tmp/controller
SMS_CONTROLLER_LIBRARY=/tmp/controller/controller python -m pytest cpp/tests/test_native_designed_controller.py \
  cpp/tests/test_native_rod_momentum.py
```

## Build and test on Windows

Use the UCRT64 shell of [MSYS2](https://www.msys2.org/). It has GCC and Qt, and it needs no Visual Studio.
The script installs the versions that the Windows version ships (decision WIN-9).
CMake refuses Microsoft's compiler, because its programs need Microsoft's runtime files (decision CPP-5).

```bash
packaging/windows/gcc/install_packages.sh
cmake -G Ninja -S cpp -B C:/b/cpp
cmake --build C:/b/cpp
python cpp/tests/windows_dlls.py C:/b/cpp/bin/sms-run-window.exe   # lists every file it loads
```

`packaging/build_core.sh` builds the five libraries and the three extensions for the setup program. The 3D views need OpenGL 3.3. On a
computer without a graphics card, `cpp/tests/mesa_for_tests.py` gives the tests one that draws in the processor.

The workflow `.github/workflows/spacemissionstudio-cpp.yml` does both on each change.

## Rules

- A calculation goes into `core/`, without Qt. Its test compares it with the Python code it replaces.
- No calculation runs in the window's thread. `test_window` measures how long the window does not answer
  while Basilisk runs, and fails at a quarter of a second.
- A new selector or property in `theme/qss.py` that `style/sheet.cpp` cannot read fails `test_native_style.py`.
  Teach it there, and compare the picture with Qt's.
- Change a page in both languages while its Python section exists. `test_native_pages.py` compares every label, unit,
  range, tip and value of the two.
- A new version of Basilisk needs the `bsk-sdk` of the same version (`packaging/constraints-extension.txt`). Each
  extension says no to another Basilisk than the one it was built for.
- Change a module of `step_modules/` in both languages. `test_native_step_modules.py`,
  `test_native_orbit_control.py` and `test_native_modules.py` compare the numbers.
- Change a plant of `firmware/` in both languages: `fil/plants/` has the other. `test_native_firmware.py` compares
  every library case of each device.
- A new module that works in each step of a run goes into `step_modules/`, not into Python (decision STEP-13).
  Give its Python twin a class in `spacemissionstudio/engine/native_modules.py`, so that value overrides act on it.
  `products.hpp` has the products in NumPy's order: use them, or the last digits of a result move.
- A change to a header of `ground_link/` alone does not run SWIG again. Touch `sms_ground_link.i` too.
- Take a C++ object into Python with `native_widgets.adopt`, never with `wrapInstance` alone.
- The packages promise glibc 2.34. With a newer GCC, `std::strtoll` and its family, `std::hypot` and `std::fmod`
  ask for a later one. For numbers use `std::from_chars`. `packaging/build_core.sh` stops when a library needs more.
  Basilisk's own C code calls `hypot`: `step_modules/older_glibc.cpp` gives it the older name of the same function.
- Use only Qt modules under the LGPL: Core, Gui, Widgets, Svg. Qt Graphs and Qt Quick 3D are GPL only
  (decision CPP-6). Nothing uses web views.
- Format the code with the repository's `.clang-format` (`pre-commit` does it).
