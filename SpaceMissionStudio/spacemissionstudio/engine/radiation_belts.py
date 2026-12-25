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
"""NASA's trapped-radiation maps AP8 (protons) and AE8 (electrons): the
omnidirectional flux above an energy at a point (B/B0, L) of the belts
(idea I42-15).

**The maps** (:data:`MAPS`). AP8 (Sawyer and Vette, 1976, NSSDC/WDC-A-R&S
76-06) and AE8 (Vette, 1991, NSSDC/WDC-A-R&S 91-24), each for solar
minimum and for solar maximum. They are static averages of measurements
of the 1960s and 1970s.

- **AP8 is in the package**: NASA's archive tape (Space Physics Data
  Facility, public domain, CC0), as ``scripts/build_radiation_data.py``
  writes it.
- **AE8 is not.** NASA's public archive does not have it. NASA's own
  Python package ``radbelt`` does, under the NASA Open Source Agreement
  1.3, which does not permit it in this package. So AE8 is downloaded
  only when the user asks (:func:`fetch`): the two data files alone, no
  code (their bytes of the published package, by HTTP range), each
  checked against its size and SHA-256. :func:`import_files` installs the
  same files from disk. Without them everything works for protons, and
  :func:`load` says what is missing. :data:`ELECTRON_SOURCE` is the one
  place that names the source.

**Reading a map** (:meth:`BeltMap.flux`) is NASA's own method, routines
TRARA1 and TRARA2 (J. Stein, 1971), as in the Orbital Radiation Package
of NASA's archive (Space Physics Data Facility, CC0). For each energy and L the map holds the decimal log of
the flux at the magnetic equator, and the steps of B/B0 in which that log
falls by 0.25. Between two L the log flux is interpolated along rays from
the origin of the plane (B/B0 - 1, log flux); between two energies
linearly in the log flux. Below 1 particle/(cm^2 s) the flux is 0.
``tests/test_radiation_belts.py`` checks this against a transcription of
the routines.

B0 is the field at the equator of the shell, M / L^3 with the M the maps
were made with (:data:`MAP_MOMENT_GAUSS`).

Numpy only: no Basilisk, no Qt.
"""

from __future__ import annotations

import functools
import json
import shutil
import urllib.error
import zlib
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .. import network
from ..hashing import file_sha256

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "radiation"
MAP_MOMENT_GAUSS = 0.311653  # [G] M of B0 = M / L^3 in the maps (TRARA1)
FLUX_FLOOR = 1.001  # [1/(cm^2 s)] a smaller flux is 0 (NASA's routine TYPE)
_LOG_STEP = 256.0  # [-] the fall of the scaled log flux per step: 0.25 of a decade (TRARA2's FISTEP)
_MAX_SCALED_L = 32766.0  # [-] (TRARA1)


class RadiationDataError(Exception):
    """A belt map is missing, is not the published one, or could not be
    fetched. Carries the reason."""


@dataclass(frozen=True)
class MapInfo:
    """One belt map: what it is, its file, and the year of the magnetic
    field it was made with (the field to read it with)."""

    key: str
    label: str
    particle: str  # "proton" or "electron"
    solar: str  # "minimum" or "maximum"
    file_name: str
    size_bytes: int  # [byte]
    sha256: str
    #: Jensen and Cain's field for 1960, or GSFC 12/66 updated to 1970 (ECSS-E-ST-10-04C, SPENVIS).
    #: IGRF at the same year stands for each.
    field_year: float


MAPS: dict[str, MapInfo] = {m.key: m for m in (
    MapInfo("ap8min", "AP8 MIN", "proton", "minimum", "ap8min.txt", 187230,
            "75ae01d4bb6a76de15aafd5bdf5a9b6aa91b87a58a703a61352c0fec3c57dd5c", 1960.0),
    MapInfo("ap8max", "AP8 MAX", "proton", "maximum", "ap8max.txt", 183991,
            "94f48a02d6e93b503e3aa1c3b216e7e1568cc160e5515ea370aa14c50d69f1bc", 1970.0),
    MapInfo("ae8min", "AE8 MIN", "electron", "minimum", "ae8min.asc", 81254,
            "4cea68a560a98e3efab4ec3b02a78a026c077453f179606a9a598698cfa34734", 1960.0),
    MapInfo("ae8max", "AE8 MAX", "electron", "maximum", "ae8max.asc", 83596,
            "73cf3ad873c8adea48c27eb7628621a03937d9f6c17b55805d32692e636815e8", 1960.0),
)}
ELECTRON_MAPS = ("ae8min", "ae8max")


@dataclass(frozen=True)
class ElectronSource:
    """Where AE8 is downloaded from: a published file, and for each map
    the bytes of it that hold the map's (deflated) data file."""

    title: str
    url: str
    page: str
    licence: str
    licence_url: str
    ranges: dict[str, tuple[int, int]]  # map key -> (first byte, number of bytes)

    @property
    def download_bytes(self) -> int:
        return sum(length for _first, length in self.ranges.values())


#: The one place that names AE8's source. A published release file on PyPI never changes.
ELECTRON_SOURCE = ElectronSource(
    title="NASA's Python package radbelt 0.1.8 (GSC-18816-1)",
    url="https://files.pythonhosted.org/packages/3d/75/c04786783888da8300ce20f3fde68cb2a4fffa0b1b3f6c56f2498009c711/"
        "radbelt-0.1.8-cp312-cp312-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
    page="https://pypi.org/project/radbelt/0.1.8/",
    licence="NASA Open Source Agreement 1.3 (NOSA-1.3)",
    licence_url="https://opensource.org/license/nasa1-3-php",
    ranges={"ae8min": (40367, 14613), "ae8max": (93066, 14884)})
MISSING_ELECTRONS = ("Electrons are missing: the AE8 maps are not installed. SpaceMissionStudio cannot ship them "
                     "(their licence, NOSA 1.3) and does not download them on its own. Reference data › "
                     "Download... › Trapped electron maps, or 'spacemissionstudio radiation-maps --fetch', gets "
                     "them from NASA's package on PyPI.")

DEFAULT_DIR = Path.home() / ".cache" / "SpaceMissionStudio" / "ae8"
_MANIFEST = "manifest.json"


# -- the installed AE8 files ----------------------------------------------------------------------

@dataclass
class InstalledMaps:
    """The installed AE8 files, and where they came from."""

    directory: str
    source: str
    installed_utc: str


def _is_the_map(path: Path, info: MapInfo) -> bool:
    try:
        return path.stat().st_size == info.size_bytes and file_sha256(path) == info.sha256
    except OSError:
        return False


def installed(directory: Path | None = None) -> InstalledMaps | None:
    """The installed AE8 maps, when both files are there with their sizes; else None."""
    folder = Path(directory) if directory is not None else DEFAULT_DIR
    try:
        entry = json.loads((folder / _MANIFEST).read_text(encoding="utf-8"))
        found = InstalledMaps(str(folder), str(entry["source"]), str(entry["installed_utc"]))
        for key in ELECTRON_MAPS:
            if (folder / MAPS[key].file_name).stat().st_size != MAPS[key].size_bytes:
                return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return found


def _install(data: dict[str, bytes], source: str, directory: Path) -> InstalledMaps:
    """Write the maps in ``data`` (map key -> the file's bytes), each checked first; all or none."""
    directory.mkdir(parents=True, exist_ok=True)
    parts = []
    try:
        for key, content in data.items():
            part = directory / (MAPS[key].file_name + ".part")
            parts.append((part, directory / MAPS[key].file_name))
            part.write_bytes(content)
            if not _is_the_map(part, MAPS[key]):
                raise RadiationDataError(f"{MAPS[key].file_name} from {source} is not NASA's {MAPS[key].label} "
                                         f"(its size or SHA-256 differs; expected {MAPS[key].sha256})")
        for part, destination in parts:
            shutil.move(str(part), str(destination))
        found = InstalledMaps(str(directory), source, datetime.now(UTC).replace(microsecond=0).isoformat())
        (directory / _MANIFEST).write_text(json.dumps(asdict(found), indent=2), encoding="utf-8")
    finally:
        for part, _destination in parts:
            part.unlink(missing_ok=True)
    return found


def fetch(directory: Path | None = None, timeout_s: float = 120.0) -> InstalledMaps:
    """Download the two AE8 data files (and nothing else of the package
    that holds them), check and install them. **Network access: only when
    the user asks.**"""
    data = {}
    for key, (first, length) in ELECTRON_SOURCE.ranges.items():
        headers = {"User-Agent": "SpaceMissionStudio", "Range": f"bytes={first}-{first + length - 1}"}
        try:
            with network.open_url(ELECTRON_SOURCE.url, "ae8", timeout_s=timeout_s, headers=headers) as response:
                if response.status != 206:  # the server would send the whole package
                    raise RadiationDataError(f"{ELECTRON_SOURCE.url} did not send only the data file asked for")
                packed = response.read(length + 1)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RadiationDataError(f"could not fetch {MAPS[key].label} from {ELECTRON_SOURCE.url}: {exc}") from exc
        try:
            unpacker = zlib.decompressobj(-zlib.MAX_WBITS)  # a zip member: raw deflate
            data[key] = unpacker.decompress(packed, MAPS[key].size_bytes + 1)
        except zlib.error as exc:
            raise RadiationDataError(f"{MAPS[key].label}: the download is damaged ({exc})") from exc
    return _install(data, ELECTRON_SOURCE.url, Path(directory) if directory else DEFAULT_DIR)


def import_files(paths, directory: Path | None = None) -> InstalledMaps:
    """Install AE8 from ``ae8min.asc`` and ``ae8max.asc`` on disk; each
    must be NASA's file, byte for byte."""
    data = {}
    paths = [Path(path) for path in paths]
    for path in paths:
        key = path.stem.lower()
        if key not in ELECTRON_MAPS:
            raise RadiationDataError(f"{path.name} is not an AE8 map: choose ae8min.asc and ae8max.asc")
        try:
            data[key] = path.read_bytes()
        except OSError as exc:
            raise RadiationDataError(f"could not read {path}: {exc}") from exc
    if len(data) != len(ELECTRON_MAPS):
        raise RadiationDataError("choose both files, ae8min.asc and ae8max.asc")
    return _install(data, str(paths[0].parent), Path(directory) if directory else DEFAULT_DIR)


# -- a map ------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Shell:
    """The flux on one L at one energy: the scaled L, the scaled log flux
    at the equator, and the scaled B/B0 - 1 at which it has fallen by one,
    two, ... steps."""

    l_scaled: int
    log_flux: int
    fall: np.ndarray


class BeltMap:
    """A belt map: :attr:`info`, its :attr:`energies_mev`, and :meth:`flux`."""

    def __init__(self, info: MapInfo, scales: tuple[float, float, float, float], values: list[int]) -> None:
        energy_scale, self._l_scale, self._b_scale, self._flux_scale = scales
        self.info = info
        self.energies_mev: list[float] = []
        self._shells: list[list[_Shell]] = []
        i = 0
        while i < len(values) and values[i] > 0:
            block = values[i:i + values[i]]
            shells, j = [], 2
            while j < len(block):
                row = block[j:j + block[j]]
                shells.append(_Shell(row[1], row[2], np.cumsum(row[3:], dtype=float)))
                j += block[j]
            self.energies_mev.append(round(block[1] / energy_scale, 3))  # 44799/6400 is 7 MeV
            self._shells.append(shells)
            i += values[i]
        if len(self._shells) < 2 or any(a >= b for a, b in zip(self.energies_mev, self.energies_mev[1:])):
            raise RadiationDataError(f"{info.file_name} is not a belt map")

    def flux(self, b_over_b0: np.ndarray, l_shell: np.ndarray, energies_mev) -> np.ndarray:
        """(n, k) the omnidirectional flux [1/(cm^2 s)] of particles above
        each of ``energies_mev`` (k,) at the points (n,). An energy
        outside the map's is a ValueError: the map has no data there."""
        energies = np.atleast_1d(np.asarray(energies_mev, dtype=float))
        low, high = self.energies_mev[0], self.energies_mev[-1]
        if len(energies) and (energies.min() < low or energies.max() > high):
            raise ValueError(f"{self.info.label} covers {low:g} to {high:g} MeV")
        l_shell = np.asarray(l_shell, dtype=float)
        # Whole numbers, as NASA's routine takes them.
        l_scaled = np.floor(np.minimum(_MAX_SCALED_L, np.nan_to_num(l_shell, nan=0.0, posinf=_MAX_SCALED_L)
                                       * self._l_scale))
        b = np.nan_to_num(np.asarray(b_over_b0, dtype=float), nan=1e9, posinf=1e9)
        b_scaled = np.floor(np.minimum(np.abs((b - 1.0) * self._b_scale), 1e12))
        logs: dict[int, np.ndarray] = {}

        def log_flux(k: int) -> np.ndarray:
            if k not in logs:
                logs[k] = _log_flux(self._shells[k], l_scaled, b_scaled) / self._flux_scale
            return logs[k]

        out = np.zeros((len(l_shell), len(energies)))
        for column, energy in enumerate(energies):
            k = 1
            while energy > self.energies_mev[k]:
                k += 1
            e1, e2 = self.energies_mev[k - 1], self.energies_mev[k]
            f1, f2 = log_flux(k - 1), log_flux(k)
            value = f1 + (f2 - f1) * (energy - e1) / (e2 - e1)
            if k > 1 and energy < e2:  # no flux at the energy above: do not go above the slope of the two below
                e0, f0 = self.energies_mev[k - 2], log_flux(k - 2)
                value = np.where(f2 > 0.0, value, np.minimum(value, f0 + (f1 - f0) * (energy - e0) / (e1 - e0)))
            flux = 10.0 ** np.maximum(value, 0.0)
            out[:, column] = np.where(flux < FLUX_FLOOR, 0.0, flux)
        return out


def _log_flux(shells: list[_Shell], l_scaled: np.ndarray, b_scaled: np.ndarray) -> np.ndarray:
    """The scaled log flux (n,) of one energy at the points (TRARA2)."""
    out = np.zeros(len(l_scaled))
    levels = np.array([shell.l_scaled for shell in shells])
    above = np.searchsorted(levels, l_scaled, side="right")  # the first shell with a greater L
    for k in np.unique(above):
        if not 0 < k < len(shells):
            continue
        at = np.flatnonzero(above == k)
        out[at] = _between(shells[k - 1], shells[k], l_scaled[at], b_scaled[at])
    return out


def _between(low: _Shell, high: _Shell, l_scaled: np.ndarray, b_scaled: np.ndarray) -> np.ndarray:
    """The scaled log flux between two shells: each ray from the origin of
    (B/B0 - 1, log flux) meets both shells' curves, and the point between
    them divides the ray as L divides the two shells."""
    if not len(low.fall) and not len(high.fall):
        return np.zeros(len(l_scaled))
    share = (l_scaled - low.l_scaled) / (high.l_scaled - low.l_scaled)
    curves = [_curve(low), _curve(high)]
    # The rays through the points of either curve, steepest first, as far as both curves go.
    slopes = np.concatenate([y[1:] / x[1:] for x, y in curves if len(x) > 1])
    last = max(y[-1] / x[-1] for x, y in curves if len(x) > 1)
    slopes = np.unique(slopes[slopes >= last])[::-1]
    crossings = [_crossing(x, y, slopes) for x, y in curves]
    x = crossings[0][None, :] + (crossings[1] - crossings[0])[None, :] * share[:, None]
    y = x * slopes[None, :]
    equator = low.log_flux + (high.log_flux - low.log_flux) * share
    x = np.concatenate([np.zeros((len(share), 1)), x], axis=1)
    y = np.concatenate([equator[:, None], y], axis=1)
    k = np.sum(x[:, 1:] < b_scaled[:, None], axis=1) + 1  # the first point at or beyond the one asked for
    inside = k < x.shape[1]  # beyond the last point: the loss cone, no flux
    rows = np.flatnonzero(inside)
    k = k[inside]
    x0, x1, y0, y1 = x[rows, k - 1], x[rows, k], y[rows, k - 1], y[rows, k]
    width = x1 - x0
    values = np.where(width > 0.0, y0 + (y1 - y0) * (b_scaled[rows] - x0) / np.where(width > 0.0, width, 1.0), 0.0)
    out = np.zeros(len(share))
    out[rows] = np.maximum(values, 0.0)
    return out


def _curve(shell: _Shell) -> tuple[np.ndarray, np.ndarray]:
    """A shell's curve: (scaled B/B0 - 1, scaled log flux), from the equator down."""
    return (np.concatenate([[0.0], shell.fall]),
            shell.log_flux - _LOG_STEP * np.arange(len(shell.fall) + 1, dtype=float))


def _crossing(x: np.ndarray, y: np.ndarray, slopes: np.ndarray) -> np.ndarray:
    """Where the rays y = slope x meet the falling curve (x, y); 0 on a shell without a curve."""
    if len(x) < 2:
        return np.zeros(len(slopes))
    with np.errstate(divide="ignore"):
        curve_slopes = np.where(x > 0.0, y / np.where(x > 0.0, x, 1.0), np.inf)
    k = np.clip(np.sum(curve_slopes[None, :] > slopes[:, None], axis=1), 1, len(x) - 1)
    x0, x1, y0, y1 = x[k - 1], x[k], y[k - 1], y[k]
    fall = np.divide(y0 - y1, x1 - x0, out=np.zeros(len(k)), where=x1 > x0)
    crosses = (x1 > x0) & (slopes + fall != 0.0)  # else the ray runs along the curve, or the curve drops straight
    return np.where(crosses, (y0 + fall * x0) / np.where(crosses, slopes + fall, 1.0), x1)


# -- reading the files --------------------------------------------------------------------------------

def _parse_cards(text: str) -> tuple[tuple[float, ...], list[int]]:
    """NASA's card deck: a card of scales, then seven values of ten columns a card."""
    cards = text.splitlines()
    words = cards[0].split()
    values = [int(card[k:k + 10]) for card in cards[1:] for k in range(0, 70, 10) if card[k:k + 10].strip()]
    return tuple(float(word) for word in words[2:6]), values


def _parse_table(text: str) -> tuple[tuple[float, ...], list[int]]:
    """The later table form (AE8): a line of eight whole numbers (the
    scales are the 4th to the 7th, the length the last), then the values,
    each line a blank and twelve of six columns (large ones touch)."""
    lines = text.splitlines()
    head = [int(word) for word in lines[0].split()]
    values = [int(line[k:k + 6]) for line in lines[1:] for k in range(1, len(line.rstrip()), 6)]
    if len(values) < head[7]:
        raise RadiationDataError("the belt map is cut short")
    return tuple(float(value) for value in head[3:7]), values


def map_path(key: str) -> Path:
    """The file of map ``key``. Raises RadiationDataError when it is an AE8 map that is not installed."""
    info = MAPS[key]
    if info.particle == "proton":
        return DATA_DIR / info.file_name
    found = installed()
    if found is None:
        raise RadiationDataError(MISSING_ELECTRONS)
    return Path(found.directory) / info.file_name


def load(key: str) -> BeltMap:
    """Map ``key`` of :data:`MAPS`, its file checked against the published
    SHA-256; read once per file version."""
    path = map_path(key)
    try:
        stat = path.stat()
        return _load(key, str(path), stat.st_size, stat.st_mtime_ns)
    except OSError as exc:
        raise RadiationDataError(f"could not read {path}: {exc}") from exc


@functools.lru_cache(maxsize=len(MAPS))
def _load(key: str, path: str, _size: int, _mtime_ns: int) -> BeltMap:
    info = MAPS[key]
    if not _is_the_map(Path(path), info):
        raise RadiationDataError(f"{path} is not NASA's {info.label} (its size or SHA-256 differs): install it again")
    parse = _parse_cards if info.particle == "proton" else _parse_table
    scales, values = parse(Path(path).read_text(encoding="ascii"))
    return BeltMap(info, scales, values)


def available(particle: str) -> bool:
    """Whether the maps of ``particle`` can be read here."""
    return particle == "proton" or installed() is not None
