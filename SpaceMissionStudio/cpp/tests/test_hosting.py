#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#

"""The C++ libraries in today's Python app: the calculations called with
ctypes (decision CPP-3) and the native plot inside a PySide6 window
(decision CPP-4).

Not part of the app's test suite, which needs no C++ build. After building
(README.md in ``cpp/``), with the build's ``bin`` folder in
``SMS_CPP_BIN``: ``python -m pytest cpp/tests/test_hosting.py``.
"""

import ctypes
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_BIN = Path(os.environ["SMS_CPP_BIN"])
_DOUBLES = ctypes.POINTER(ctypes.c_double)


def _library(name):
    if sys.platform == "win32":
        os.add_dll_directory(str(_BIN))
        return ctypes.CDLL(str(_BIN / f"lib{name}.dll"))
    return ctypes.CDLL(str(_BIN / f"lib{name}.so"))


@pytest.fixture(scope="module")
def core():
    library = _library("sms_core")
    library.sms_display_indices.argtypes = [_DOUBLES, ctypes.c_int64, ctypes.c_int64,
                                            ctypes.POINTER(ctypes.c_int64), ctypes.POINTER(ctypes.c_int64)]
    assert library.sms_core_abi() == 1
    return library


def _display_indices(core, values, max_points):
    values = np.ascontiguousarray(values, dtype=float)
    indices, kept = np.empty(len(values), dtype=np.int64), ctypes.c_int64()
    assert core.sms_display_indices(values.ctypes.data_as(_DOUBLES), len(values), max_points,
                                    indices.ctypes.data_as(ctypes.POINTER(ctypes.c_int64)), kept) == 0
    return indices[:kept.value]


@pytest.mark.parametrize("count", [0, 1, 99, 100, 101, 1237, 100_003])
@pytest.mark.parametrize("max_points", [100, 1001])
def test_the_library_picks_the_samples_the_app_picks(core, count, max_points):
    from spacemissionstudio.gui.results_widget import _display_indices as in_python

    values = np.random.default_rng(count).normal(size=count).round(1)  # rounded: many equal samples
    values[::7] = np.nan
    values[5::41] = np.inf
    values[200:260] = np.nan  # a stretch without a finite sample
    assert np.array_equal(_display_indices(core, values, max_points), in_python(values, max_points))


def test_python_goes_on_while_the_library_calculates(core):
    values = np.random.default_rng(1).normal(size=20_000_000)
    done = threading.Event()
    worker = threading.Thread(target=lambda: (_display_indices(core, values, 10_000), done.set()))
    switch = sys.getswitchinterval()
    sys.setswitchinterval(5.0)  # a call that kept the interpreter lock would now hold this thread to its end
    try:
        worker.start()
        turns = 0
        while not done.is_set():
            turns += 1
            time.sleep(0.0005)
    finally:
        sys.setswitchinterval(switch)
        worker.join()
    assert turns > 5


def test_the_native_plot_lives_in_a_pyside6_window(tmp_path):
    import PySide6.QtSvg  # noqa: F401 -- the library takes PySide6's Qt, which must be loaded before it
    from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
    from shiboken6 import Shiboken

    app = QApplication.instance() or QApplication([])
    plots = _library("sms_plots")
    plots.sms_time_plot_new.argtypes, plots.sms_time_plot_new.restype = [ctypes.c_void_p], ctypes.c_void_p
    plots.sms_time_plot_title.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
    plots.sms_time_plot_lines.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p), ctypes.c_int64,
                                          _DOUBLES, _DOUBLES, ctypes.c_int64]

    window = QWidget()
    window.resize(640, 400)
    address = plots.sms_time_plot_new(Shiboken.getCppPointer(window)[0])
    plot = Shiboken.wrapInstance(address, QWidget)
    QVBoxLayout(window).addWidget(plot)
    window.show()
    app.processEvents()
    empty = window.grab().toImage()

    time_s = np.linspace(0.0, 7200.0, 5001)
    values = np.column_stack([np.sin(time_s / 500.0), np.cos(time_s / 500.0)])
    plots.sms_time_plot_title(address, "Körper".encode(), b"rad")
    plots.sms_time_plot_lines(address, (ctypes.c_char_p * 2)(b"x", b"y"), 2, time_s.ctypes.data_as(_DOUBLES),
                              values.ctypes.data_as(_DOUBLES), len(time_s))
    app.processEvents()
    drawn = window.grab().toImage()
    assert plot.parent() is window and plot.size().width() > 500
    assert drawn != empty
    colours = {drawn.pixelColor(x, y).name() for x in range(0, 640, 2) for y in range(60, 340, 2)}
    assert len(colours) > 5  # two lines, a grid and their edges

    window.deleteLater()  # the window owns the C++ plot
    app.processEvents()
