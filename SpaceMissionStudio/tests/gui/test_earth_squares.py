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
"""The squares of the Earth close up (decisions GLB-1 and GLB-2) as they
are shipped: ``gui/assets/mission_view/earth_day_tiles``, read here as
``cpp/view3d/globe.h`` describes them."""

import hashlib
import struct
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.gui.ground_map_widget import ASSETS, TEXTURE_4K

pytestmark = pytest.mark.requires_gui

FOLDER = ASSETS / "earth_day_tiles"
LIST = Path(__file__).resolve().parents[2] / "docs" / "THIRD_PARTY_ASSETS.md"
COARSEST, FINEST = 3, 6


def _index() -> dict:
    """``{(level, x, y): (file, first byte, bytes)}`` of all squares."""
    out = {}
    for path in sorted(FOLDER.glob("*.tiles")):
        size = path.stat().st_size
        with path.open("rb") as file:
            magic, pixels, count = struct.unpack("<8s2I", file.read(16))
            assert (magic, pixels) == (b"SMSTILE1", 512), path.name
            for level, x, y, length, at in struct.iter_unpack("<4IQ", file.read(24 * count)):
                assert at + length <= size and (level, x, y) not in out, path.name
                out[level, x, y] = (path, at, length)
    return out


def _colours(data: bytes, across: int, down: int) -> np.ndarray:
    """(down, across, 3) the picture in ``data``, averaged to that size."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage

    image = QImage.fromData(data)
    assert not image.isNull()
    image = image.scaled(across, down, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGB888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(down, image.bytesPerLine())
    return rows[:, :3 * across].reshape(down, across, 3).astype(float)


def test_the_whole_earth_has_its_coarsest_squares_and_each_finer_one_a_coarser():
    """So a view always has a square to fall back to, and the search for
    finer ones, which goes from coarse to fine, finds them all."""
    places = set(_index())
    assert {level for level, _x, _y in places} == set(range(COARSEST, FINEST + 1))
    assert {(x, y) for level, x, y in places if level == COARSEST} == {(x, y) for x in range(16) for y in range(8)}
    assert not [(level, x, y) for level, x, y in places if level > COARSEST and (level - 1, x // 2, y // 2) not in places]


def test_every_square_is_a_jpeg():
    """The Qt of the Windows version reads JPEG and no WebP: with that, the
    Earth stayed blurred there."""
    kinds = set()
    for path, at, _length in _index().values():
        with path.open("rb") as file:
            file.seek(at)
            kinds.add(file.read(3))
    assert kinds == {b"\xff\xd8\xff"}


def test_each_square_is_where_its_number_says(qapp):
    """Every coarsest square, and some of the finest, has the colours that
    the picture of the whole Earth has there."""
    index = _index()
    whole = _colours(TEXTURE_4K.read_bytes(), 1024, 512)
    fine = sorted(place for place in index if place[0] == FINEST)[::200]
    for level, x, y in [*(place for place in index if place[0] == COARSEST), *fine]:
        path, at, length = index[level, x, y]
        with path.open("rb") as file:
            file.seek(at)
            pixels = 512 >> level  # of the whole picture, across a square
            square = _colours(file.read(length), pixels, pixels)
        there = whole[y * pixels:(y + 1) * pixels, x * pixels:(x + 1) * pixels]
        assert np.abs(square - there).mean() < 6.0, (level, x, y)


def test_the_files_are_those_that_the_list_of_sources_names():
    """``docs/THIRD_PARTY_ASSETS.md`` has the SHA-256 of each picture of
    the Earth, and no file is larger than the repository takes (10 MB)."""
    text = LIST.read_text(encoding="utf-8")
    files = [*sorted(FOLDER.glob("*.tiles")), TEXTURE_4K, ASSETS / "earth_day_2k.jpg"]
    assert len(files) > 2
    for path in files:
        row = f"`mission_view/{path.relative_to(ASSETS).as_posix()}` ({path.stat().st_size:,} bytes) | "
        assert row + f"`{hashlib.sha256(path.read_bytes()).hexdigest()}`" in text, path.name
        assert path.stat().st_size < 10_000_000
