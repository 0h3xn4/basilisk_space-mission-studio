# The C++ part

This folder holds the C++ code of SpaceMissionStudio. It grows step by step, and it replaces the Python code
that makes the app slow. Basilisk stays as it is. The decisions CPP-1 to CPP-6 say how the parts fit
together (`changes/decisions/` until the next release, then `docs/DECISIONS.md`).

**No installer holds this code yet.** The app you start is still the Python one.

| Folder | What it holds | Needs |
|---|---|---|
| `core/` | The calculations, and `sms_core`: the same as a library with a C interface, which today's Python app can call | Standard C++20 |
| `engine/` | The client of the Basilisk process (`spacemissionstudio/engine_host.py`) | Qt Core |
| `plots/` | The native time plot, and `sms_plots`: the same for today's PySide6 window | Qt Widgets |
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

You need GCC 13 or later, CMake 3.25 or later, Ninja and Qt 6.4 or later with its headers. For the test inside
PySide6, Qt must be the version PySide6 brings.

```bash
cmake -G Ninja -S cpp -B /tmp/sms-cpp        # add -DCMAKE_PREFIX_PATH=... for a Qt in its own folder
cmake --build /tmp/sms-cpp
export SMS_ENGINE_PYTHON=/path/to/python      # the one with SpaceMissionStudio and Basilisk
QT_QPA_PLATFORM=offscreen ctest --test-dir /tmp/sms-cpp --output-on-failure
SMS_CPP_BIN=/tmp/sms-cpp/bin python -m pytest cpp/tests/test_hosting.py
/tmp/sms-cpp/bin/sms-run-window               # try it
```

## Build and test on Windows

Use the UCRT64 shell of [MSYS2](https://www.msys2.org/). It has GCC and Qt, and it needs no Visual Studio.
CMake refuses Microsoft's compiler, because its programs need Microsoft's runtime files (decision CPP-5).

```bash
pacman -S mingw-w64-ucrt-x86_64-{gcc,cmake,ninja,qt6-base,python}
cmake -G Ninja -S cpp -B C:/b/cpp
cmake --build C:/b/cpp
python cpp/tests/windows_dlls.py C:/b/cpp/bin/sms-run-window.exe   # lists every file it loads
```

The workflow `.github/workflows/spacemissionstudio-cpp.yml` does both on each change.

## Rules

- A calculation goes into `core/`, without Qt. Its test compares it with the Python code it replaces.
- No calculation runs in the window's thread. `test_window` measures how long the window does not answer
  while Basilisk runs, and fails at a quarter of a second.
- Use only Qt modules under the LGPL: Core, Gui, Widgets. Qt Graphs and Qt Quick 3D are GPL only
  (decision CPP-6). Nothing uses web views.
- Format the code with the repository's `.clang-format` (`pre-commit` does it).
