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

Sources of the Earth and the stars (NASA Goddard Space Flight Center Scientific Visualization
Studio, svs.gsfc.nasa.gov; "All of our content is in the public domain
(unless otherwise noted)", https://svs.gsfc.nasa.gov/help/, read
2026-11-10), each checked against the SHA-256 below before use:

* **Earth:** SVS 2915, "Blue Marble - A Seamless Image Mosaic of the
  Earth", ``bluemarble-west-4096.png`` (longitude -180 to 0 degrees) and
  ``bluemarble-east-4096.png`` (0 to 180 degrees), 4096 x 4096 each,
  equirectangular, north up. Credit: NASA Goddard Space Flight Center
  Scientific Visualization Studio; Blue Marble data courtesy of Reto
  Stockli (NASA/GSFC).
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

* ``earth_day_4k.jpg``: west and east side by side (8192 x 4096,
  longitude -180 to 180 degrees left to right), resized to 4096 x 2048
  (Lanczos), JPEG quality 88; ``earth_day_2k.jpg``: the same at
  2048 x 1024, quality 85 (the 3D View's reduced quality).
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

``--download`` fetches the originals into ``DIR`` first (the Earth and
the stars 58 MB, the other bodies 7.7 GB, most of it the Moon); ``--only
planets`` or ``--only earth-and-stars`` makes one half. The SHA-256 of
every output is printed; ``docs/THIRD_PARTY_ASSETS.md`` records them and
the versions of the tools that made the committed files.
"""

from __future__ import annotations

import argparse
import hashlib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "spacemissionstudio" / "gui" / "assets" / "mission_view"
_SVS = "https://svs.gsfc.nasa.gov/vis/a000000"
_USGS = "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic"  # linked from the maps' own pages
SOURCES = {
    "bluemarble-west-4096.png": (f"{_SVS}/a002900/a002915/bluemarble-west-4096.png",
                                 "c9fab796a66645bf03537522d9c152bd8af9ef97081de177b6fee2cd25a945d7"),
    "bluemarble-east-4096.png": (f"{_SVS}/a002900/a002915/bluemarble-east-4096.png",
                                 "374c94c0d5060044c28fec4c72348cd15f5c06e039fc7a876cc241a0bd80798a"),
    "starmap_2020_4k.exr": (f"{_SVS}/a004800/a004851/starmap_2020_4k.exr",
                            "69b841cd048c2ef35543eb1c5819b322530e78aa4b0cab97ec1de3ef56a4ddcd"),
}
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
    digest, recorded = sha256(path), (SOURCES | PLANET_SOURCES)[name][1]
    if digest != recorded:
        raise SystemExit(f"{name}: SHA-256 {digest} is not the recorded {recorded}")
    return path


def earth(sources: Path) -> list[Path]:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = None
    west = Image.open(verified(sources, "bluemarble-west-4096.png")).convert("RGB")
    east = Image.open(verified(sources, "bluemarble-east-4096.png")).convert("RGB")
    whole = Image.new("RGB", (west.width + east.width, west.height))
    whole.paste(west, (0, 0))
    whole.paste(east, (west.width, 0))
    out = []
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
    parser.add_argument("--only", choices=("earth-and-stars", "planets"), help="make only these")
    parser.add_argument("--download", action="store_true", help="download the originals into --sources first")
    args = parser.parse_args(argv)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for part, wanted, make in (("earth-and-stars", SOURCES, (earth, stars)), ("planets", PLANET_SOURCES, (planets,))):
        if args.only in (None, part):
            if args.download:
                fetch(args.sources, wanted)
            for path in (path for each in make for path in each(args.sources)):
                print(f"{sha256(path)}  {path.name} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
