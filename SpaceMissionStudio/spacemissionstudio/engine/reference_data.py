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
"""Every reference data file the tool uses, with its source, dates and
checksum (UX/UI guidelines: "the model panel shows each file's version,
date and source"; "a warning when data is out of date").

:func:`inventory` only reads local files; nothing here touches the
network. Downloads stay in their modules (:mod:`.kernels`,
:mod:`.spaceweather`, :mod:`.earth_orientation`), started by the user.
:data:`DOWNLOADS` names what each download fetches, from where and about
how much, so a consent prompt can say so before anything is fetched.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, UTC
from pathlib import Path

from .. import dependencies
from . import radiation_belts

SPACE_WEATHER_STALE_DAYS = 60  # [day] observed data older than this is flagged


@dataclass
class ReferenceFile:
    kind: str  # "SPICE kernel", "gravity field", "magnetic model", "Earth orientation", ...
    name: str
    status: str  # "ok", "missing", "out of date", or NOT_DOWNLOADED (optional, on request)
    source: str = ""
    path: str = ""
    size_bytes: int | None = None
    sha256: str = ""
    installed_utc: str = ""
    covers: str = ""  # the dates the data covers, where it has any
    note: str = ""


# An optional file the installers do not carry and nothing needs until a
# scenario or project asks for it: absent, it is "not downloaded", which
# needs no attention (the Eros files, ITU-R P.676-13). Download... or
# Import file... in the Reference data dialog installs it.
NOT_DOWNLOADED = "not downloaded"


def needs_attention(file: ReferenceFile) -> bool:
    """Whether ``file`` is a problem to show: anything but present and
    current, or an optional file not downloaded."""
    return file.status not in ("ok", NOT_DOWNLOADED)


@dataclass
class Download:
    """What a consented download fetches: shown to the user before it starts."""

    key: str
    title: str
    source: str
    files: list[str] = field(default_factory=list)
    approx_size: str = ""
    licence: str = ""  # the data's own licence, where it is not free to pass on: named before the download


DOWNLOADS: dict[str, Download] = {
    "support_data": Download(
        "support_data", "Support data (SPICE kernels, gravity fields, magnetic model, albedo maps)",
        "NAIF (naif.jpl.nasa.gov) and the Basilisk repository (raw.githubusercontent.com/AVSLab)",
        ["naif0012.tls", "de430.bsp", "de-403-masses.tpc", "pck00010.tpc", "GGM03S.txt", "GGM2BData.txt",
         "WMM2025.COF", "Earth_ALB_2018_CERES_All_5x5.csv", "Mars_ALB_TES_5x5.csv"],
        "about 116 MB, only the files that are missing"),
    "space_weather": Download(
        "space_weather", "Space weather (observed F10.7 and Ap, 45-day forecast)",
        "CelesTrak, https://celestrak.org/SpaceData/SW-All.csv", ["SW-All.csv"], "about 3 MB"),
    "earth_orientation": Download(
        "earth_orientation", "Earth orientation (IERS-based NAIF Earth PCKs)",
        "NAIF, https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/",
        ["earth_<dates>_combined.bpc", "earth_latest_high_prec.bpc", "their comment files"], "about 36 MB"),
    "small_bodies": Download(
        "small_bodies", "Small bodies (433 Eros: ephemeris and shape model)",
        "NAIF, https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/asteroids/a_old_versions/ (ephemeris), "
        "the Basilisk repository (shape)", ["eros_1900_2100.bsp", "eros007790.tab"], "about 5 MB"),
    "planetary_ephemeris": Download(
        "planetary_ephemeris", "Planetary ephemeris DE440 (JPL, 2020)",
        "NAIF, https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/", ["de440.bsp"], "114 MiB"),
    "itu_p676": Download(
        "itu_p676", "Gaseous attenuation (ITU-R P.676-13, data file Part 1)",
        "ITU, https://www.itu.int/oth/R1101000002/en", ["R-REC-P.676-13-Part1.txt"], "44 kB"),
    "ae8": Download(
        "ae8", "Trapped electron maps (NASA AE8 MIN and MAX)",
        f"{radiation_belts.ELECTRON_SOURCE.title}, {radiation_belts.ELECTRON_SOURCE.page} (only its two data files, "
        "none of its code)", ["ae8min.asc", "ae8max.asc"],
        f"{radiation_belts.ELECTRON_SOURCE.download_bytes / 1e3:.0f} kB",
        f"{radiation_belts.ELECTRON_SOURCE.licence}, {radiation_belts.ELECTRON_SOURCE.licence_url}. This licence "
        "covers the two files, not SpaceMissionStudio: you take them under it, from their publisher."),
}


# The kind of a support-data file, by the class of Basilisk's support-data
# registry (``dataFetcher.DataFile``) it belongs to: what the file is, read
# from where Basilisk files it, never guessed from its name (UI audit B4 and
# B9, UI-49). A class Basilisk adds later shows the unknown kind until it is
# named here (a test checks that every class is).
SUPPORT_DATA_KINDS = {
    "EphemerisData": "SPICE kernel",
    "LocalGravData": "gravity field",
    "MagneticFieldData": "magnetic model",
    "AlbedoData": "albedo map",
    "AtmosphereData": "atmosphere table",
    "AtmRadioFreqDampData": "radio attenuation table",
    "DentonGEOData": "plasma model table",
    "SkyBrightnessData": "sky brightness map",
}
UNKNOWN_SUPPORT_DATA_KIND = "support data file"

# The kind of file of a key of a run's ``provenance.data_files`` (the
# simulation service names them; "spice:de430.bsp" is a SPICE kernel), as
# the inventory names its kind. A trace names its data files by these keys
# (``engine.trace.Trace.data_files``); the Trace panel shows the kind and
# opens the file's row of the Reference data window (slice TR-R1a-12).
DATA_FILE_KINDS = {"gravity_field": "gravity field", "magnetic_field": "magnetic model", "albedo_map": "albedo map",
                   "atmosphere_table": "atmosphere table", "space_weather": "space weather",
                   "space_weather_forecast": "solar-activity prediction", "shape_model": "shape model",
                   "spice": "SPICE kernel", "earth_orientation": "Earth orientation"}


def data_file_kind(key: str) -> str:
    """The kind of reference data file of the provenance key ``key``."""
    return DATA_FILE_KINDS.get(key.partition(":")[0], "reference data file")


def file_of_key(files: list[ReferenceFile], key: str) -> int | None:
    """The index in ``files`` (an inventory) of the file of the provenance
    key ``key``: the file of that name ("spice:de430.bsp" is de430.bsp),
    else the first of its kind; None when there is none."""
    name = key.partition(":")[2]
    if name:
        found = next((i for i, file in enumerate(files) if file.name == name), None)
        if found is not None:
            return found
    kind = data_file_kind(key)
    return next((i for i, file in enumerate(files) if file.kind == kind), None)


def support_data_kind(entry) -> str:
    """The kind of support-data file ``entry`` (a member of one of
    ``dataFetcher.DataFile``'s classes)."""
    return SUPPORT_DATA_KINDS.get(type(entry).__name__, UNKNOWN_SUPPORT_DATA_KIND)


def _sha256(path: Path) -> str:
    """SHA-256 of a file, as the run's provenance records it (a large file
    hashed once and its hash kept, :func:`dependencies.file_record`); empty
    when it cannot be read."""
    return str(dependencies.file_record(path).get("sha256", ""))


def _mtime_utc(path: Path) -> str:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).isoformat(timespec="seconds")
    except OSError:
        return ""


def _support_files() -> list[ReferenceFile]:
    try:
        import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
        from Basilisk.utilities.supportDataTools import dataFetcher

        from . import kernels
    except ImportError:
        return [ReferenceFile("support data", "SPICE kernels, gravity field, magnetic model", "missing",
                              note="Basilisk is not installed")]
    files = []
    for kernel, status in zip(kernels.ALL_SUPPORT_DATA_FILES, kernels.cached_statuses()):
        rel = dataFetcher.relpath(kernel)
        kind = support_data_kind(kernel)  # by its registry class (UI-49)
        source = dataFetcher.POOCH.get_url(rel)
        if not status.available:
            files.append(ReferenceFile(kind, kernel.value, "missing", source, note=status.error or ""))
            continue
        path = Path(status.path)
        files.append(ReferenceFile(kind, kernel.value, "ok", source, str(path), path.stat().st_size, _sha256(path),
                                   _mtime_utc(path),
                                   note="checksum checked" if dataFetcher.POOCH.registry.get(rel) else ""))
    return files


def _space_weather_files(today: date) -> list[ReferenceFile]:
    from . import spaceweather

    files = []
    record = spaceweather.installed_record()
    try:
        used = spaceweather.real_data_path("bundled")
    except spaceweather.SpaceWeatherError as exc:  # a package that ships none, nothing fetched yet (Q-02)
        files.append(ReferenceFile("space weather", "SW-All", "missing", spaceweather.CELESTRAK_URLS["SW-All"],
                                   note=str(exc)))
        used = None
    shipped = spaceweather.BUNDLED_DATA_PATH if spaceweather.BUNDLED_DATA_PATH.exists() else None
    for path, source in ((shipped, "bundled with SpaceMissionStudio (CelesTrak SW-All)"),
                         (Path(record["path"]) if record else None, record["source"] if record else "")):
        if path is None:
            continue
        try:
            data = spaceweather.load_celestrak(path)
        except spaceweather.SpaceWeatherError as exc:
            files.append(ReferenceFile("space weather", path.name, "missing", source, str(path), note=str(exc)))
            continue
        observed = max((d for d, r in data.days.items() if r.kind == "observed"), default=None)
        stale = observed is not None and (today - observed).days > SPACE_WEATHER_STALE_DAYS
        in_use = used is not None and Path(path) == Path(used)
        note = "in use" if in_use else "not in use (the other file is newer)"
        files.append(ReferenceFile(
            "space weather", path.name, "out of date" if stale and in_use else "ok", source,
            str(path), path.stat().st_size, (record or {}).get("sha256", "") if path != spaceweather.BUNDLED_DATA_PATH
            else _sha256(path), _mtime_utc(path), f"{data.first_date} to {data.last_date} (observed to {observed})",
            note + (f"; observed data end {observed}" if stale else "")))
    msfc = spaceweather.installed_msfc_path()
    if msfc is None:
        files.append(ReferenceFile("solar-activity prediction", "NASA MSFC prediction", "missing",
                                   spaceweather.MSFC_PAGE_URL, note=f"not installed; {spaceweather.NO_DATA_HINT}"))
        return files
    source = ("bundled with SpaceMissionStudio (NASA MSFC, December 2026)" if msfc == spaceweather.MSFC_BUNDLED_PATH
              else f"NASA MSFC, fetched from {spaceweather.MSFC_PAGE_URL}")
    files.append(ReferenceFile("solar-activity prediction", msfc.name, "ok", source, str(msfc), msfc.stat().st_size,
                               _sha256(msfc), _mtime_utc(msfc),
                               note="95th, 50th and 5th percentiles (ESA AD10 Sec. 5.9)"))
    return files


def _earth_orientation_files(now: datetime) -> list[ReferenceFile]:
    from . import earth_orientation

    kernels = earth_orientation.installed()
    if not kernels:
        return [ReferenceFile("Earth orientation", "IERS-based Earth PCKs", "missing", earth_orientation.NAIF_PCK_URL,
                              note="runs use IAU_EARTH (about 160 m/day of error at 400 km)")]
    files = []
    for kernel in kernels:
        until = kernel.high_accuracy_until
        stale = kernel.role == "high_precision" and until is not None and until < now
        files.append(ReferenceFile("Earth orientation", Path(kernel.path).name, "out of date" if stale else "ok",
                                   kernel.source, kernel.path, kernel.size_bytes, kernel.sha256, kernel.installed_utc,
                                   (f"high accuracy until {until:%Y-%m-%d}" if kernel.role == "high_precision"
                                    else f"1962-2126, measured to {kernel.last_datum_utc[:10] if kernel.last_datum_utc else '?'}"),
                                   kernel.role.replace("_", " ")))
    return files


def _small_body_files() -> list[ReferenceFile]:
    from . import small_bodies

    files = []
    for body in small_bodies.BODIES.values():
        kernel = small_bodies.installed(body.name)
        if kernel is None:
            files.append(ReferenceFile("small-body ephemeris", body.spk_name, NOT_DOWNLOADED, body.spk_url,
                                       covers=body.spk_covers.replace("/", " to "),
                                       note=f"Optional: needed only for runs around {body.title}. "
                                            f"Download... > {DOWNLOADS['small_bodies'].title} installs it."))
        else:
            files.append(ReferenceFile("small-body ephemeris", Path(kernel.path).name, "ok", kernel.source,
                                       kernel.path, kernel.size_bytes, kernel.sha256, kernel.installed_utc,
                                       body.spk_covers.replace("/", " to "), "checksum checked"))
        try:
            shape = small_bodies.shape_path(body)
        except ImportError:
            shape = None
        name = f"{body.shape_data_file}.tab"
        if shape is None:
            files.append(ReferenceFile("shape model", name, NOT_DOWNLOADED,
                                       note=f"Optional: needed only for polyhedral gravity around {body.title}. "
                                            f"Download... > {DOWNLOADS['small_bodies'].title} installs it."))
        else:
            files.append(ReferenceFile("shape model", name, "ok", "Basilisk support data", str(shape),
                                       shape.stat().st_size, _sha256(shape), _mtime_utc(shape),
                                       note="checksum checked"))
    return files


def _ephemeris_files() -> list[ReferenceFile]:
    from . import ephemerides

    files = []
    for ephemeris in ephemerides.DOWNLOADABLE.values():
        found = ephemerides.installed(ephemeris.name)
        covers = ephemeris.covers.replace("/", " to ")
        if found is None:
            files.append(ReferenceFile("planetary ephemeris", ephemeris.file_name, NOT_DOWNLOADED, ephemeris.url,
                                       covers=covers,
                                       note=f"Optional: needed only for runs with Ephemeris {ephemeris.name}. "
                                            f"Download... > {DOWNLOADS['planetary_ephemeris'].title} installs it."))
        else:
            files.append(ReferenceFile("planetary ephemeris", Path(found.path).name, "ok", found.source, found.path,
                                       found.size_bytes, found.sha256, found.installed_utc, covers,
                                       "checksum checked"))
    return files


def _itu_files() -> list[ReferenceFile]:
    from . import gaseous_attenuation as gases

    found = gases.installed()
    if found is None:
        return [ReferenceFile("ITU-R recommendation data", gases.PART1_NAME, NOT_DOWNLOADED, gases.PART1_URL,
                              note="Optional: needed only when a project sets link.atmospheric_loss: itu_r_p676. "
                                   "The installers cannot carry it (the ITU allows its reproduction only with "
                                   f"permission). Download... > {DOWNLOADS['itu_p676'].title} fetches it "
                                   "(44 kB, from the ITU).")]
    path = Path(found.path)
    matches = _sha256(path) == gases.PART1_SHA256
    return [ReferenceFile("ITU-R recommendation data", gases.PART1_NAME, "ok" if matches else "missing", found.source,
                          found.path, found.size_bytes, found.sha256, found.installed_utc,
                          note="checksum checked" if matches else "not the ITU's file: download it again")]


def belt_files() -> list[ReferenceFile]:
    """The trapped-radiation maps: AP8 (in the package) and AE8 (on request)."""
    belts = radiation_belts
    files = []
    found = belts.installed()
    for info in belts.MAPS.values():
        if info.particle == "proton":
            path, source, when = belts.DATA_DIR / info.file_name, "in SpaceMissionStudio (NASA, public domain)", ""
        elif found is None:
            files.append(ReferenceFile("radiation belt map", info.file_name, NOT_DOWNLOADED, belts.ELECTRON_SOURCE.page,
                                       note=f"Optional: {info.label}, the electrons of Orbit › Radiation belts. "
                                            f"Download... > {DOWNLOADS['ae8'].title} installs it "
                                            f"({belts.ELECTRON_SOURCE.licence})."))
            continue
        else:
            path, source, when = Path(found.directory) / info.file_name, found.source, found.installed_utc
        sha256 = _sha256(path)
        matches = sha256 == info.sha256
        files.append(ReferenceFile("radiation belt map", info.file_name, "ok" if matches else "missing", source,
                                   str(path), path.stat().st_size, sha256, when,
                                   note=f"{info.label}, checksum checked" if matches
                                   else f"not NASA's {info.label}: install it again"))
    return files


GRAVITY_DIR = Path(__file__).resolve().parents[1] / "data" / "gravity"
#: The gravity fields of the package (engine.gravity_field): the file, what it holds, its SHA-256.
GRAVITY_FILES = {
    "grgm900c.txt": ("Moon, GRGM900C to degree 180 (NASA GSFC, from GMAT's data)",
                     "699363aa3281894b0b95a9c82a9f11d3805f3609087e7f667da69fc7b1f1c69b"),
    "mgnp180u.txt": ("Venus, MGNP180U to degree 70 (JPL, from GMAT's data)",
                     "4ee0c1b9fb24d5109ac2f47a9fb2e43bb9b76fdc8ac19535883662054e594a90"),
    "hgm008.txt": ("Mercury, HgM008 to degree 100 (NASA GSFC, Planetary Data System)",
                   "fab279faddc9fe3ea8fab4a301bd9df23333b45a918dc4d500cbe472ea5cfb06"),
    "jup365.txt": ("Jupiter, the zonal terms J2 to J10 of JUP365 (JPL, NAIF)",
                   "8093b424e709b1388a303357d8a5ca71e2eaa25e301a549ad10e1329eae88c96"),
}


def gravity_files() -> list[ReferenceFile]:
    """The gravity fields that are in the package (the Earth's and Mars's
    are support data)."""
    files = []
    for name, (label, expected) in GRAVITY_FILES.items():
        path = GRAVITY_DIR / name
        sha256 = _sha256(path)
        matches = sha256 == expected
        files.append(ReferenceFile("gravity field", name, "ok" if matches else "missing", "in SpaceMissionStudio",
                                   str(path), path.stat().st_size if path.is_file() else 0, sha256,
                                   note=f"{label}, checksum checked" if matches
                                   else f"not the file of this version ({label}): install SpaceMissionStudio again"))
    return files


def inventory(now: datetime | None = None) -> list[ReferenceFile]:
    """Every reference data file, local reads only. Never raises: a part
    that cannot be read is listed as missing with the reason."""
    now = now or datetime.now(UTC).replace(tzinfo=None)
    files: list[ReferenceFile] = []
    for part, args in ((_support_files, ()), (_space_weather_files, (now.date(),)), (_earth_orientation_files, (now,)),
                       (_small_body_files, ()), (_ephemeris_files, ()), (_itu_files, ()), (belt_files, ()),
                       (gravity_files, ())):
        try:
            files += part(*args)
        except Exception as exc:  # noqa: BLE001 -- the panel must show the rest
            files.append(ReferenceFile(part.__name__.strip("_").replace("_", " "), "-", "missing", note=str(exc)))
    return files
