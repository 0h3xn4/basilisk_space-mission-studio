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
#
"""Prepare the textures of Results › 3D View from the originals of NASA
and the U.S. Geological Survey.

Sources of the Earth and the stars, each checked against the SHA-256
below before use (``NASA_IMAGES.txt`` beside the images has the terms):

* **Earth:** "Blue Marble: Next Generation" with topography and
  bathymetry, July 2004, NASA Earth Observatory (R. Stockli, E. Vermote,
  N. Saleous, R. Simmon and D. Herring, 2005): eight pictures of 21600 x
  21600, 90 degrees each, A to D from west to east, 1 north and 2 south
  of the equator, equirectangular, north up, 500 m per pixel at the
  equator. Credit: NASA Earth Observatory.
* **Stars:** SVS 4851, "Deep Star Maps 2020", ``starmap_2020_4k.exr``
  (4096 x 2048, half-float linear RGB, celestial coordinates, centred on
  right ascension 0 h, right ascension increasing to the left). Credit:
  NASA/Goddard Space Flight Center Scientific Visualization Studio; star
  data from Hipparcos, Tycho-2, UCAC3 and Gaia DR2 (ESA/Gaia/DPAC).

Sources of the other bodies (42 review I42-47; ``PLANET_IMAGES.txt``
beside the images has the terms, read 2026-12-27):

* **Mars, Mercury, Venus and the Moon:** global mosaics of the USGS
  Astrogeology Science Center, public domain, equirectangular, north up,
  longitude -180 to 180 degrees east, left to right. The files are plain
  numbers one band after the other behind a header, so they are read as
  such and no TIFF reader is needed (:data:`MOSAICS`).
* **Jupiter:** PIA07782, Cassini's map of December 2000, NASA/JPL/Space
  Science Institute. Its page does not say which longitude is where, and
  the clouds drift, so a cloud's place on the drawn planet means nothing.

Processing (``spacemissionstudio/gui/assets/mission_view/``):

* ``earth_day_tiles/*.tiles``: the Earth close up, for the C++ view
  (``cpp/view3d/globe.h`` describes the files). Each of the eight
  pictures is resized to 16384 x 16384 (Lanczos), its deep sea made
  lighter (:data:`SEA_LIFT`), then halved three times: levels 6 to 3, 0.6 to 4.9 km per pixel at the equator, cut into
  squares of 512 x 512, JPEG quality :data:`TILE_QUALITY`. A square that
  says no more than the one of twice its size (:data:`TILE_DETAIL`) is
  left out: the open sea and the ice.
* ``earth_day_4k.jpg``: level 3 halved, 4096 x 2048, longitude -180 to
  180 degrees left to right, JPEG quality 88; ``earth_day_2k.jpg``: the
  same at 2048 x 1024, quality 85 (the 3D View's reduced quality).
* ``stars_4k.jpg``: the linear values times 1.0, clipped to [0, 1],
  encoded with the sRGB transfer curve, JPEG quality 85;
  ``stars_2k.jpg``: the linear values averaged over 2 x 2 pixels first,
  then the same, 2048 x 1024. The orientation is NASA's (right ascension
  0 h in the middle, increasing to the left).
* ``<body>_4k.jpg``: a mosaic averaged over whole pixels to 8192 or more
  across, resized to 4096 x 2048 (Lanczos), its gaps (black) filled from
  what is around them (:func:`filled`), JPEG quality 85;
  ``<body>_2k.jpg``: that at 2048 x 1024, quality 82. Venus is a radar
  map without colours: it is tinted (:data:`VENUS_TINT`). Mercury's three
  bands reach into the infrared (1000, 750 and 430 nm), which would paint
  a grey planet blue: it is drawn with their mean.

Tools, used here only, never at run time: Pillow (resizing, JPEG) and the
OpenEXR Python bindings (reading the EXR). Run from the SpaceMissionStudio
folder::

    python scripts/prepare_mission_view_textures.py --sources DIR [--download]

``--download`` fetches the originals into ``DIR`` first (the Earth
419 MB, the stars 25 MB, the other bodies 7.7 GB, most of it the Moon); ``--only
planets``, ``--only earth`` or ``--only stars`` makes one part. The Earth
needs about 7 GB of memory and five minutes on four processors. The SHA-256 of
every output is printed; ``docs/THIRD_PARTY_ASSETS.md`` records them and
the versions of the tools that made the committed files.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import struct
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "spacemissionstudio" / "gui" / "assets" / "mission_view"
_SVS = "https://svs.gsfc.nasa.gov/vis/a000000"
_USGS = "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic"  # linked from the maps' own pages
_BMNG = "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography-bathymetry/july"
_SQUARE = "world.topo.bathy.200407.3x21600x21600.{}.jpg"
#: The Earth's eight pictures: column (west to east) and row (north, south) of each, and its SHA-256.
SQUARES = {
    "A1": (0, 0, "cda310b5a180c7a7da95a605bc3a3a3fa082ecf870e0d9ea48994813216bcb70"),
    "B1": (1, 0, "15d8ceb55676e6b3e7fdcd72217d1edd665b5e7f7396c606e7b98c427b28558e"),
    "C1": (2, 0, "ee8490ab1eb35d620d8d1ad8e69b3234c0b050e4eddb80e7232a2d165e475aa0"),
    "D1": (3, 0, "47480a4e98289d830adc689c32356771a83cd55a003cdbf32db7ade2a6609b56"),
    "A2": (0, 1, "1f0b66979774a6a5704d6e597024e80b9e1fe71ab64ca871d195763ae625ad02"),
    "B2": (1, 1, "37ce4c49ff093781eb1da10c14876cea317dfdf4d93af44d8e0c3b394bcd86d7"),
    "C2": (2, 1, "3237e61c6ed8eaab15d7cdf797b6de3ee5c62314aa05381478b76dabcba2660b"),
    "D2": (3, 1, "6883c2d0141b8165e0c336a3df7535bd494d56e75b0d1bce6d25719644237ea5"),
}
EARTH_SOURCES = {_SQUARE.format(name): (f"{_BMNG}/{_SQUARE.format(name)}", digest)
                 for name, (_column, _row, digest) in SQUARES.items()}
STAR_SOURCES = {
    "starmap_2020_4k.exr": (f"{_SVS}/a004800/a004851/starmap_2020_4k.exr",
                            "69b841cd048c2ef35543eb1c5819b322530e78aa4b0cab97ec1de3ef56a4ddcd"),
}
#: What the darkest sea gets on top [of 255; red, green, blue]: on the globe, lit from the side, it was all but black.
#: It ends where blue reaches SEA_BRIGHT, the shallow sea, and where blue leads by less than SEA_LEAD, the land.
SEA_LIFT = (6.0, 10.0, 34.0)
SEA_BRIGHT, SEA_LEAD = 110.0, 14.0
TILE_PX = 512
TILE_LEVELS = (6, 5, 4, 3)  # a level has 2^(level + 1) x 2^level squares; level 2 is earth_day_4k.jpg
TILE_QUALITY = {6: 60, 5: 68, 4: 76, 3: 84}  # [-] of JPEG, by level
TILE_DETAIL = 4.0  # [of 255] rms of what a square adds, in its busiest 32 x 32 pixels; less is not kept
TILE_FILE_BYTES = 9_000_000  # [bytes] a file is closed after this: the repository takes none over 10 MB
TILE_MAGIC = b"SMSTILE1"
JUPITER = "PIA07782.jpg"
PLANET_SOURCES = {
    "Mars_Viking_ClrMosaic_global_925m.tif": (f"{_USGS}/Mars_Viking_ClrMosaic_global_925m.tif", "5b3c6bea36cec0ec65b9ce5927db6b1c555c5fae60a227c774f9fcaecdf5bb33"),
    "Mercury_MESSENGER_ClrMosaic_global_665m_v3.tif": (f"{_USGS}/Mercury_MESSENGER_ClrMosaic_global_665m_v3.tif",
                                                       "dfd0af2895bc91b028576359b2a0da6c86b5381619fd8e6d58d7d62876362032"),
    "Venus_Magellan_C3-MDIR_Global_Mosaic_2025m.tif": (
        f"{_USGS}/Venus_Magellan_C3-MDIR_Global_Mosaic_2025m.tif",
        "833d5368564b626a787b6d0a2b2432a0afaa89f72d4b46e5221a19b3a01ec380"),
    "Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif": (
        f"{_USGS}/Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif", "87159ead1888ae31bb647e957ec60943022b707ec804cb5353a304575936fd55"),
    JUPITER: ("https://assets.science.nasa.gov/content/dam/science/psd/photojournal/pia/pia07/pia07782/PIA07782.jpg",
              "6b835ddd8036ea9efd25def04f75aa60b69b096025a37eeae5e9b6978e0a2281"),
}
#: Each mosaic: its file, the byte its numbers start at, and its bands, lines and samples (its ``.lbl`` file).
MOSAICS = {
    "mars": ("Mars_Viking_ClrMosaic_global_925m.tif", 277367, (3, 11530, 23059)),
    "mercury": ("Mercury_MESSENGER_ClrMosaic_global_665m_v3.tif", 277317, (3, 11527, 23054)),
    "venus": ("Venus_Magellan_C3-MDIR_Global_Mosaic_2025m.tif", 75753, (1, 9388, 18775)),
    "moon": ("Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif", 874303, (1, 54582, 109164)),
}
VENUS_TINT = (1.25, 1.0, 0.68)  # [-] of red, green and blue: a warm yellow, as its clouds and its light look
STAR_EXPOSURE = 1.0  # [-] linear scale before the sRGB curve


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(sources: Path, wanted: dict) -> None:
    sources.mkdir(parents=True, exist_ok=True)
    for name, (url, _digest) in wanted.items():
        if not (sources / name).is_file():
            print(f"downloading {url}")
            urllib.request.urlretrieve(url, sources / name)  # noqa: S310 -- a fixed https URL


def verified(sources: Path, name: str) -> Path:
    path = sources / name
    digest, recorded = sha256(path), (EARTH_SOURCES | STAR_SOURCES | PLANET_SOURCES)[name][1]
    if digest != recorded:
        raise SystemExit(f"{name}: SHA-256 {digest} is not the recorded {recorded}")
    return path


def with_lighter_sea(picture):
    """``picture`` with the deep sea lifted by :data:`SEA_LIFT`."""
    import numpy as np
    from PIL import Image

    pixels = np.array(picture)
    for rows in np.array_split(pixels, max(1, len(pixels) // 512)):  # views of it, one strip after the other
        red, green, blue = np.moveaxis(rows.astype(np.float32), 2, 0)
        deep = (np.clip((blue - np.maximum(red, green)) / SEA_LEAD, 0.0, 1.0) * np.clip(1.0 - blue / SEA_BRIGHT, 0.0, 1.0))
        rows += np.rint(deep[..., None] * np.array(SEA_LIFT, np.float32)).astype(np.uint8)
    return Image.fromarray(pixels)


def _adds(square, coarser) -> bool:
    """Whether ``square`` shows more than ``coarser``, the same ground in
    half the pixels: in its busiest 32 x 32 pixels, or an island in the
    sea would go with the sea."""
    import numpy as np
    from PIL import Image

    fine = np.asarray(square, dtype=np.int16)
    rough = np.asarray(coarser.resize(square.size, Image.Resampling.BICUBIC), dtype=np.int16)
    blocks = ((fine - rough) ** 2).mean(axis=2).reshape(TILE_PX // 32, 32, TILE_PX // 32, 32).mean(axis=(1, 3))
    return bool(blocks.max() >= TILE_DETAIL**2)


def _square_tiles(sources: Path, name: str) -> tuple[dict, bytes]:
    """The tiles ``{(level, x, y): JPEG bytes}`` of one of the Earth's
    eight pictures, x from longitude -180 degrees to the east and y from the
    north pole to the south, and its part of the 4k picture (1024 x 1024, RGB)."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = None
    column, row, _digest = SQUARES[name]
    whole = Image.open(verified(sources, _SQUARE.format(name))).convert("RGB")
    size = TILE_PX << (TILE_LEVELS[0] - 1)
    whole = whole.resize((size, size), Image.Resampling.LANCZOS)
    picture = with_lighter_sea(whole)
    del whole
    tiles = {}
    for level in TILE_LEVELS:
        half = picture.reduce(2)
        across = picture.width // TILE_PX
        for y in range(across):
            for x in range(across):
                at = (column * across + x, row * across + y)
                box = (x * TILE_PX, y * TILE_PX, (x + 1) * TILE_PX, (y + 1) * TILE_PX)
                square = picture.crop(box)
                finer = any((level + 1, 2 * at[0] + a, 2 * at[1] + b) in tiles for a in (0, 1) for b in (0, 1))
                if level == TILE_LEVELS[-1] or finer or _adds(square, half.crop([v // 2 for v in box])):
                    data = io.BytesIO()
                    square.save(data, "JPEG", quality=TILE_QUALITY[level], optimize=True, progressive=True)
                    tiles[level, *at] = data.getvalue()
        picture = half
    return tiles, picture.tobytes()


def _write_tiles(folder: Path, tiles: dict) -> list[Path]:
    """The files of ``folder``, coarse levels first (``cpp/view3d/globe.h``)."""
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.tiles"):
        old.unlink()
    files: list[list] = [[]]
    room = TILE_FILE_BYTES
    for place in sorted(tiles):
        if room < len(tiles[place]):
            files.append([])
            room = TILE_FILE_BYTES
        files[-1].append(place)
        room -= len(tiles[place])
    out = []
    for number, places in enumerate(files, 1):
        index, body = [], []
        at = len(TILE_MAGIC) + 8 + 24 * len(places)
        for level, x, y in places:
            data = tiles[level, x, y]
            index.append(struct.pack("<4IQ", level, x, y, len(data), at))
            body.append(data)
            at += len(data)
        out.append(folder / f"{number:02d}.tiles")
        out[-1].write_bytes(b"".join([TILE_MAGIC, struct.pack("<2I", TILE_PX, len(places)), *index, *body]))
    return out


def earth(sources: Path) -> list[Path]:
    from PIL import Image

    whole = Image.new("RGB", (4096, 2048))
    tiles: dict = {}
    with ProcessPoolExecutor(2) as pool:  # each holds a picture of 1.4 GB
        for name, (made, part) in zip(SQUARES, pool.map(_square_tiles, [sources] * len(SQUARES), SQUARES)):
            tiles |= made
            column, row, _digest = SQUARES[name]
            whole.paste(Image.frombytes("RGB", (1024, 1024), part), (1024 * column, 1024 * row))
    out = _write_tiles(ASSETS / "earth_day_tiles", tiles)
    for level in sorted(TILE_LEVELS):
        kept = [len(data) for (of, _x, _y), data in tiles.items() if of == level]
        print(f"level {level}: {len(kept)} of {2 << 2 * level} squares, {sum(kept) / 1e6:.1f} MB")
    for name, size, quality in (("earth_day_4k.jpg", (4096, 2048), 88), ("earth_day_2k.jpg", (2048, 1024), 85)):
        whole.resize(size, Image.Resampling.LANCZOS).save(ASSETS / name, "JPEG", quality=quality, optimize=True)
        out.append(ASSETS / name)
    return out


def _srgb(linear):
    import numpy as np

    linear = np.clip(linear * STAR_EXPOSURE, 0.0, 1.0)
    encoded = np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * np.power(linear, 1.0 / 2.4) - 0.055)
    return np.round(encoded * 255.0).astype(np.uint8)


def stars(sources: Path) -> list[Path]:
    import numpy as np
    import OpenEXR
    from PIL import Image

    with OpenEXR.File(str(verified(sources, "starmap_2020_4k.exr"))) as exr:
        linear = np.asarray(exr.channels()["RGB"].pixels, dtype=np.float64)  # (2048, 4096, 3)
    half = linear.reshape(linear.shape[0] // 2, 2, linear.shape[1] // 2, 2, 3).mean(axis=(1, 3))
    out = []
    for name, pixels in (("stars_4k.jpg", linear), ("stars_2k.jpg", half)):
        Image.fromarray(_srgb(pixels), "RGB").save(ASSETS / name, "JPEG", quality=85, optimize=True)
        out.append(ASSETS / name)
    return out


def _averaged(path: Path, start: int, shape: tuple[int, int, int]):
    """The mosaic's numbers averaged over whole pixels to 8192 or more
    across, (lines, samples, bands); black, which is no data, is left out."""
    import numpy as np

    raw = np.memmap(path, np.uint8, "r", start, shape)
    step = shape[2] // 8192
    lines, samples = shape[1] // step, shape[2] // step
    out = np.zeros((lines, samples, shape[0]), dtype=np.uint8)
    for band in range(shape[0]):
        for line in range(lines):
            block = raw[band, line * step:(line + 1) * step, :samples * step].reshape(step, samples, step)
            known = np.maximum((block > 0).sum(axis=(0, 2)), 1)
            out[line, :, band] = np.round(block.sum(axis=(0, 2), dtype=np.uint32) / known)
    return out


def filled(pixels):
    """``pixels`` (lines, samples, bands) with its black ones replaced by
    the mean of what is around them: from a picture of half the size, that
    is filled the same way first."""
    import numpy as np

    known = (pixels > 0).any(axis=2, keepdims=True).astype(float)
    if known.all() or min(pixels.shape[:2]) < 2:
        return pixels
    lines, samples = pixels.shape[0] // 2, pixels.shape[1] // 2
    blocks = (lines, 2, samples, 2, -1)
    weight = known[:2 * lines, :2 * samples].reshape(blocks).sum(axis=(1, 3))
    half = (pixels * known)[:2 * lines, :2 * samples].reshape(blocks).sum(axis=(1, 3)) / np.maximum(weight, 1.0)
    coarse = filled(half)
    for axis in (0, 1):  # back to this size, smoothly
        size = pixels.shape[axis]
        at = np.clip((np.arange(size) + 0.5) / 2.0 - 0.5, 0.0, coarse.shape[axis] - 1.0)
        low = np.floor(at).astype(int)
        high = np.minimum(low + 1, coarse.shape[axis] - 1)
        part = (at - low).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
        coarse = coarse.take(low, axis) * (1.0 - part) + coarse.take(high, axis) * part
    return np.where(known > 0, pixels, coarse)


def planets(sources: Path) -> list[Path]:
    import numpy as np
    from PIL import Image

    maps = {"jupiter": Image.open(verified(sources, JUPITER)).convert("RGB")}
    for body, (name, start, shape) in MOSAICS.items():
        pixels = _averaged(verified(sources, name), start, shape)
        if body != "mars":
            pixels = np.repeat(np.round(pixels.mean(axis=2, keepdims=True)).astype(np.uint8), 3, axis=2)
        gaps = (pixels == 0).all(axis=2)
        small = Image.fromarray(pixels, "RGB").resize((4096, 2048), Image.Resampling.LANCZOS)
        # A pixel that a gap reaches into is a gap: the resizing has darkened it.
        reached = np.asarray(Image.fromarray(gaps).convert("L").resize((4096, 2048), Image.Resampling.BOX)) > 0
        whole = np.asarray(small, dtype=float).clip(1.0)
        whole[reached] = 0.0
        whole = filled(whole) * (VENUS_TINT if body == "venus" else 1.0)
        maps[body] = Image.fromarray(np.round(whole).clip(0, 255).astype(np.uint8), "RGB")
    out = []
    for body, whole in maps.items():
        for kind, size, quality in (("4k", (4096, 2048), 85), ("2k", (2048, 1024), 82)):
            out.append(ASSETS / f"{body}_{kind}.jpg")
            whole.resize(size, Image.Resampling.LANCZOS).save(out[-1], "JPEG", quality=quality, optimize=True)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--sources", type=Path, required=True, help="folder holding the original files")
    parser.add_argument("--only", choices=("earth", "stars", "planets"), help="make only these")
    parser.add_argument("--download", action="store_true", help="download the originals into --sources first")
    args = parser.parse_args(argv)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for part, wanted, make in (("earth", EARTH_SOURCES, earth), ("stars", STAR_SOURCES, stars), ("planets", PLANET_SOURCES, planets)):
        if args.only in (None, part):
            if args.download:
                fetch(args.sources, wanted)
            for path in make(args.sources):
                print(f"{sha256(path)}  {path.name} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
