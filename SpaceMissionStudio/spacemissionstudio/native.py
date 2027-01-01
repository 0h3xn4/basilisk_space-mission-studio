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
#
#
"""The calculations in C++ (``cpp/core``, decision CPP-3), called with
``ctypes``: faster than numpy, and without the interpreter lock, so the
window goes on while they run.

The library ``sms_core`` comes with the installers, in the package's folder
``_native``; ``SMS_CORE_LIBRARY`` names another file (a developer's build).
Without it (an install from source) :func:`core` is None and each caller
uses its numpy code, which gives the same results (decision CPP-7).
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from ctypes import POINTER, c_char_p, c_double, c_int, c_int64, c_uint8, c_void_p
from functools import lru_cache
from pathlib import Path

import numpy as np

_log = logging.getLogger(__name__)

#: ``sms_core_abi`` of the library this module calls.
_ABI = 1
_DOUBLES = POINTER(c_double)
_INTEGERS = POINTER(c_int64)

_SIGNATURES = {
    "sms_display_indices": (c_int, [_DOUBLES, c_int64, c_int64, _INTEGERS, _INTEGERS]),
    "sms_orbit_elements": (c_int, [c_double, _DOUBLES, _DOUBLES, c_int64, c_int, _DOUBLES, POINTER(c_uint8)]),
    "sms_mean_elements": (c_int, [c_double, c_double, _DOUBLES, c_int64, _DOUBLES, POINTER(c_uint8)]),
    "sms_csv_rows": (c_int64, [_DOUBLES, _DOUBLES, c_int64, c_int64, c_char_p, c_int64]),
    "sms_scene_new": (c_void_p, [c_double]),
    "sms_scene_free": (None, [c_void_p]),
    "sms_scene_add_planes": (c_int, [c_void_p, _DOUBLES, _DOUBLES, _DOUBLES, _DOUBLES, _DOUBLES, c_int64]),
    "sms_scene_add_curved": (c_int, [c_void_p, _DOUBLES, _DOUBLES, _DOUBLES, c_int, c_double, c_double]),
    "sms_mesh_new": (c_void_p, [_DOUBLES, c_int64]),
    "sms_mesh_free": (None, [c_void_p]),
    "sms_scene_add_mesh": (c_int, [c_void_p, _DOUBLES, c_void_p]),
    "sms_scene_nearest": (c_int, [c_void_p, _DOUBLES, _DOUBLES, c_int64, POINTER(c_uint8), _DOUBLES, _INTEGERS]),
}


@lru_cache(maxsize=1)
def core() -> ctypes.CDLL | None:
    """The library, or None where this installation has none."""
    name = "libsms_core.dll" if sys.platform == "win32" else "libsms_core.so"
    path = Path(os.environ.get("SMS_CORE_LIBRARY") or Path(__file__).parent / "_native" / name)
    if not path.is_file():
        return None
    try:
        library = ctypes.CDLL(str(path.resolve()))
        if library.sms_core_abi() != _ABI:
            raise OSError(f"interface {library.sms_core_abi()}, not {_ABI}")
        for function, (result, arguments) in _SIGNATURES.items():
            getattr(library, function).restype = result
            getattr(library, function).argtypes = arguments
    except (OSError, AttributeError) as error:
        _log.warning("The C++ calculations in %s cannot be used (%s); the slower Python ones run", path, error)
        return None
    return library


def _doubles(values):
    """A contiguous array of ``values`` and its address. Keep the array as long as the address is in use."""
    array = np.ascontiguousarray(values, dtype=float)
    return array, array.ctypes.data_as(_DOUBLES)


def _done(code: int) -> None:
    if code != 0:
        raise ValueError("the C++ calculation refused its arguments")


def display_indices(values, max_points: int) -> np.ndarray:
    """``gui.results_widget._display_indices`` in C++."""
    array, address = _doubles(values)
    indices, kept = np.empty(len(array), dtype=np.int64), c_int64()
    _done(core().sms_display_indices(address, len(array), max_points, indices.ctypes.data_as(_INTEGERS), kept))
    return indices[:kept.value]


_CSV_NUMBER = 18  # [-] characters of a number at most, with what follows it (cpp/core/csv_rows.h)


def csv_rows(time_s, values) -> bytes:
    """The rows of ``engine.results.TimeSeries.to_csv`` in C++ (decision FAST-5): ``values`` is ``(n, columns)``."""
    times, times_address = _doubles(time_s)
    table, table_address = _doubles(values)
    rows, columns = table.shape
    room = rows * (columns + 1) * _CSV_NUMBER
    text = ctypes.create_string_buffer(max(room, 1))
    written = core().sms_csv_rows(times_address, table_address, rows, columns, text, room)
    _done(0 if written >= 0 else -1)
    return ctypes.string_at(text, written)


#: The orbital elements in the order of the C interface, named as ``engine.service`` names them.
_ELEMENTS = ("a", "e", "i", "raan", "argp", "true_anomaly")


def _elements(call, count: int) -> tuple[dict[str, np.ndarray], np.ndarray]:
    values, done = np.empty((len(_ELEMENTS), count)), np.zeros(count, dtype=np.uint8)
    _done(call(values.ctypes.data_as(_DOUBLES), done.ctypes.data_as(POINTER(c_uint8))))
    return {name: values[k].copy() for k, name in enumerate(_ELEMENTS)}, np.flatnonzero(done == 0)


@lru_cache(maxsize=1)
def _numpy_fuses() -> bool:
    """Whether numpy's product of three numbers each rounds once per step (``fma``): with AVX-512 it does, on other
    processors each product and each sum is rounded. The last digit of this square shows it."""
    a = [0.1, 0.1, 0.4]
    return float(np.dot(a, a)) != a[0] * a[0] + a[1] * a[1] + a[2] * a[2]


def orbit_elements(mu: float, r_m, v_m_s) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """``orbitalMotion.rv2elem`` of each position and velocity (``(n, 3)``
    arrays) in C++ (decision FAST-2), and the numbers of the samples it
    leaves to the Python code."""
    r, r_address = _doubles(r_m)
    v, v_address = _doubles(v_m_s)
    return _elements(lambda values, done: core().sms_orbit_elements(mu, r_address, v_address, len(r), _numpy_fuses(),
                                                                    values, done), len(r))


def mean_elements(req_m: float, j2: float, osculating: dict) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """``engine.service._mean_elements`` in C++, and the numbers of the samples it leaves to the Python code."""
    given, address = _doubles(np.stack([osculating[name] for name in _ELEMENTS]))
    return _elements(lambda values, done: core().sms_mean_elements(req_m, j2, address, given.shape[1], values, done),
                     given.shape[1])


class Mesh:
    """A mesh's triangles, ready for rays; several scenes can hold it."""

    def __init__(self, a, b, c):
        self._library = core()
        _corners, address = _doubles(np.stack([a, b, c], axis=1))
        self.handle = self._library.sms_mesh_new(address, len(a))
        if not self.handle:
            raise MemoryError("no memory for the mesh")

    def __del__(self):
        if getattr(self, "handle", None):
            self._library.sms_mesh_free(self.handle)


class Scene:
    """The parts of a model, ready for rays (``model3d.raycast.Scene``)."""

    def __init__(self, epsilon: float):
        self._library = core()
        self._parts = 0
        self._handle = self._library.sms_scene_new(epsilon)
        if not self._handle:
            raise MemoryError("no memory for the scene")

    def __del__(self):
        if getattr(self, "_handle", None):
            self._library.sms_scene_free(self._handle)

    def _placed(self, bounds, rotation, position):
        self._parts += 1
        return [_doubles(np.concatenate(bounds)), _doubles(rotation), _doubles(position)]

    def add_planes(self, bounds, rotation, position, normals, offsets) -> None:
        """A box, panel or prism: inside is ``n . x <= c`` for each plane."""
        given = [*self._placed(bounds, rotation, position), _doubles(normals), _doubles(offsets)]
        _done(self._library.sms_scene_add_planes(self._handle, *(address for _, address in given), len(offsets)))

    def add_curved(self, bounds, rotation, position, shape: str, radius_m: float, height_m: float) -> None:
        given = self._placed(bounds, rotation, position)
        kind = {"cylinder": 1, "cone": 2, "sphere": 3}[shape]
        _done(self._library.sms_scene_add_curved(self._handle, *(address for _, address in given), kind,
                                                 radius_m, height_m))

    def add_mesh(self, bounds, mesh: Mesh) -> None:
        self._parts += 1
        _box, address = _doubles(np.concatenate(bounds))
        _done(self._library.sms_scene_add_mesh(self._handle, address, mesh.handle))

    def nearest(self, origins, directions, skipped) -> tuple[np.ndarray, np.ndarray]:
        """``(distance, part number)`` of the first part each ray meets;
        parts whose number is in ``skipped`` are ignored."""
        o, o_address = _doubles(origins)
        d, d_address = _doubles(directions)
        distance, part = np.empty(len(o)), np.empty(len(o), dtype=np.int64)
        skip = (c_uint8 * self._parts)()
        for k in skipped:
            skip[k] = 1
        _done(self._library.sms_scene_nearest(self._handle, o_address, d_address, len(d), skip,
                                              distance.ctypes.data_as(_DOUBLES), part.ctypes.data_as(_INTEGERS)))
        return distance, part
