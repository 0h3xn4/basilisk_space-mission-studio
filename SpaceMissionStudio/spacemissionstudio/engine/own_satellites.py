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
"""The satellites that users save into the gallery themselves (decisions
OWN-1 to OWN-7): saved once, and then offered in every scenario beside the
satellites of :mod:`.satellite_gallery`.

They belong to the user and not to a scenario, so they are in the app's own
folder (:func:`folder`), one folder for each::

    ~/.spacemissionstudio/satellites/<key>/
        satellite.json   its name, kind, description, mass and size
        scenario.json    the satellite: an ordinary scenario file with one spacecraft
        picture.png      its picture, where the computer could draw one
        meshes/          its imported 3D files

The satellite itself is a scenario file, so a later version of the app reads
it as it reads any older scenario, and the app opens it like one too.
``satellite.json`` is written last: a folder without it is no satellite.

What belongs to the mission is not saved (:data:`.satellite_gallery._MISSION`):
the orbit, the maneuvers, the station keeping, and pointing at a ground
station or at another spacecraft."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from .. import __version__, scenario_files
from ..hashing import file_sha256
from ..schema import flight_software
from ..schema.scenario import (
    GravityConfig,
    Scenario,
    ScenarioValidationError,
    SimSettings,
    attitude_timeline_reference_errors,
    scenario_text,
)
from . import satellite_gallery as gallery

FORMAT = "spacemissionstudio-satellite"
FORMAT_VERSION = 1
FACTS, SCENARIO, PICTURE, MESHES = "satellite.json", "scenario.json", "picture.png", "meshes"

MAX_NAME_CHARS = 60
MAX_DESCRIPTION_CHARS = 300
_MAX_FACTS_BYTES = 64 * 1024  # [byte] a larger satellite.json is not the app's


class OwnSatelliteError(Exception):
    """A satellite that cannot be saved, read or deleted, with the reason."""


@dataclass(frozen=True)
class OwnSatellite(gallery.Satellite):
    """A satellite that the user saved: ``folder`` is its own, ``stored``
    its facts, ``saved`` the day (``YYYY-MM-DD``) and ``version`` the
    version of the app that saved it."""

    folder: Path = Path()
    stored: dict = field(default_factory=dict, compare=False)
    saved: str = ""
    version: str = ""

    @property
    def facts(self) -> dict:
        return self.stored

    @property
    def picture(self) -> Path:
        """Its picture, which is not there when the computer that saved it could not draw it."""
        return self.folder / PICTURE

    @property
    def spacecraft_name(self) -> str:
        return self.folder.name

    @property
    def has_meshes(self) -> bool:
        return (self.folder / MESHES).is_dir()


def folder() -> Path:
    """``~/.spacemissionstudio/satellites``."""
    return Path.home() / ".spacemissionstudio" / "satellites"


# -- reading ------------------------------------------------------------------------------------------------------------

def _read(path: Path) -> OwnSatellite:
    """The satellite in the folder ``path``. Raises :class:`OwnSatelliteError`."""
    try:
        with (path / FACTS).open("rb") as stream:
            data = stream.read(_MAX_FACTS_BYTES + 1)
        if len(data) > _MAX_FACTS_BYTES:
            raise ValueError("the file is too large")
        said = json.loads(data.decode("utf-8"))
        if not isinstance(said, dict) or said.get("format") != FORMAT:
            raise ValueError("this is not a file of the gallery")
        if said["version"] > FORMAT_VERSION:
            raise ValueError("a newer version of SpaceMissionStudio saved it")
        texts = [said[name] for name in ("name", "kind", "description", "saved", "app_version")]
        facts, step_s = said["facts"], said["step_s"]
        sizes = [facts[name] for name in ("size_m", "bus_m") if facts[name] is not None]
        float(facts["mass_kg"]), int(facts["parts"]), [[float(v) for v in (x, y, z)] for x, y, z in sizes]
        if not all(isinstance(text, str) for text in texts) or not texts[0]:
            raise ValueError("its name is missing")
        step_s = None if step_s is None else float(step_s)  # [s]
        view, up = (tuple(float(value) for value in said[name]) for name in ("view", "up"))
        if len(view) != 3 or len(up) != 3:
            raise ValueError("its view has three numbers")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        reason = f"{exc.args[0]} is missing" if isinstance(exc, KeyError) else str(exc)
        raise OwnSatelliteError(f"{path / FACTS}: {reason}") from exc
    name, kind, description, saved, version = texts
    variant = gallery.Variant(path.name, file=str(path / SCENARIO), step_s=step_s)
    return OwnSatellite(f"own:{path.name}", name, kind, description, (variant,), view, up, folder=path, stored=facts,
                        saved=saved, version=version)


def listed() -> tuple[list[OwnSatellite], list[str]]:
    """The user's satellites by name, and why each other folder cannot be read."""
    found, problems = [], []
    try:
        folders = sorted(path for path in folder().iterdir() if path.is_dir() and not path.name.startswith("."))
    except FileNotFoundError:
        return [], []
    except OSError as exc:
        return [], [f"{folder()}: {exc.strerror or exc}"]
    for path in folders:
        if not (path / FACTS).is_file():  # a save that did not end
            continue
        try:
            found.append(_read(path))
        except OwnSatelliteError as exc:
            problems.append(str(exc))
    return sorted(found, key=lambda satellite: satellite.name.casefold()), problems


def named(name: str, among) -> OwnSatellite | None:
    """The one of ``among`` called ``name``, in any case."""
    return next((satellite for satellite in among if satellite.name.casefold() == name.strip().casefold()), None)


def name_problem(name: str) -> str:
    """Why ``name`` cannot name a satellite, "" when it can."""
    if not name.strip():
        return "Give the satellite a name."
    if len(name.strip()) > MAX_NAME_CHARS:
        return f"The name has {len(name.strip())} characters. It can have {MAX_NAME_CHARS}."
    if any(unicodedata.category(character) == "Cc" for character in name):
        return "The name has a character that cannot be shown."
    return ""


# -- saving -------------------------------------------------------------------------------------------------------------

def _scenario_of(spacecraft, setup: gallery.Setup, name: str) -> Scenario:
    """A scenario with ``spacecraft`` alone in it, without what belongs to
    its mission. It is about the Earth and has the other bodies of
    ``setup``, so a pointing at the Sun or the Moon stays."""
    made = copy.deepcopy(spacecraft)
    made.name = name
    gallery._clear(made, gallery._MISSION)
    made.orbit = gallery._placeholder_orbit()
    if made.fsw_mode == "locationPointing":
        gallery._clear(made, ("fsw_mode", "fsw_params"))
    if made.model is not None:  # the model has copies of the library's materials; its file stays with the project
        made.model.material_library = None
        for material in made.model.materials:
            material.library = None
    gravity, central = setup.gravity, setup.gravity.central_body
    bodies = [body for body in gravity.third_body_perturbers if body != "earth"]
    if central == "sun" and "sun" not in bodies:
        bodies.append("sun")
    rate_s = setup.sim_settings.dynamics_task_rate_s  # [s]
    scenario = Scenario(name=name, epoch_utc="2030-01-01T00:00:00", spacecraft=[made],
                        simulation_mode="orbit_only" if setup.orbit_only else "full_attitude",
                        gravity=GravityConfig(third_body_perturbers=bodies),
                        sim_settings=SimSettings(dynamics_task_rate_s=rate_s))
    if attitude_timeline_reference_errors(scenario, made):
        gallery._clear(made, ("fsw_mode", "fsw_params", "attitude_timeline"))
    if flight_software.reference_problems(scenario, made):
        made.flight_software.modes, made.flight_software.transitions = [], []
    return scenario


def _free_folder(name: str) -> Path:
    """A folder that is not there yet, called like ``name`` in letters that
    also name a spacecraft."""
    plain = unicodedata.normalize("NFKD", name.replace("ß", "ss").replace("ı", "i")).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:40].strip("-")
    if not base or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", base):  # Windows keeps these for devices
        base = f"satellite-{base}".strip("-")
    path, n = folder() / base, 1
    while path.exists():
        n += 1
        path = folder() / f"{base}-{n}"
    return path


def _write(into: Path, files: dict[str, bytes]) -> None:
    """``files``, by name, into the folder ``into``. Each is written beside
    its place first, and they take their places when all are there: a full
    disk leaves what was there, and a reader never sees half a file."""
    temporary = {name: into / f"{name}.tmp" for name in files}
    try:
        for name, data in files.items():
            temporary[name].write_bytes(data)
        for name, path in temporary.items():
            os.replace(path, into / name)
    finally:
        for path in temporary.values():
            path.unlink(missing_ok=True)


def _keep_meshes(model, base_dir, into: Path) -> None:
    """Copy the 3D files of ``model`` into the folder ``into``, each in a
    folder named after its content (so two files of one name do not meet,
    and the same file is not kept twice), and point the model at them."""
    from ..model3d.mesh_files import companion_files

    for mesh in model.meshes:
        source = scenario_files.resolve(mesh.path, base_dir)
        place = Path(MESHES) / file_sha256(source)[:12] / source.name
        for file in [source, *companion_files(source)]:
            target = (into / place).parent / file.relative_to(source.parent)
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, target)
        mesh.path = place.as_posix()


def _facts_text(satellite: OwnSatellite) -> bytes:
    said = {"format": FORMAT, "version": FORMAT_VERSION, "name": satellite.name, "kind": satellite.kind,
            "description": satellite.description, "saved": satellite.saved, "app_version": satellite.version,
            "view": list(satellite.view), "up": list(satellite.up), "step_s": satellite.variants[0].step_s,
            "facts": satellite.stored}
    return (json.dumps(said, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def save(spacecraft, setup: gallery.Setup, name: str, kind: str, description: str = "", *, picture: bytes = b"",
         view=(1.0, -1.2, 0.7), up=(0.0, 0.0, 1.0), base_dir=None, replaces: OwnSatellite | None = None) -> OwnSatellite:
    """Save ``spacecraft`` as the satellite ``name``, in place of
    ``replaces`` when given. ``setup`` has the settings of its scenario,
    ``picture`` is a PNG file, seen from ``view`` with the body axis ``up``
    up, and ``base_dir`` the folder that its mesh paths start from. The spacecraft given is not changed. Raises
    :class:`OwnSatelliteError` when it cannot be saved; nothing is then
    left of a new one, and one that it replaces is as it was."""
    from ..model3d import model as model3d

    name, description = name.strip(), description.strip()
    if problem := name_problem(name):
        raise OwnSatelliteError(problem)
    derived = None
    if spacecraft.model is not None:
        derived = model3d.derive(spacecraft.model, base_dir)
        if derived.errors:
            raise OwnSatelliteError(f"Its 3D model has a problem: {derived.errors[0]}")
    path = replaces.folder if replaces is not None else _free_folder(name)
    scenario = _scenario_of(spacecraft, setup, path.name)
    scenario.description = description
    try:
        scenario.validate()
    except ScenarioValidationError as exc:
        raise OwnSatelliteError(f"The spacecraft has a problem to solve first: {exc}") from exc
    made = scenario.spacecraft[0]
    step_s = None if setup.orbit_only else scenario.sim_settings.dynamics_task_rate_s  # [s]
    satellite = OwnSatellite(
        f"own:{path.name}", name, kind, description,
        (gallery.Variant(path.name, file=str(path / SCENARIO), step_s=step_s),),
        (float(view[0]), float(view[1]), float(view[2])), (float(up[0]), float(up[1]), float(up[2])), folder=path,
        stored=gallery.facts_of(made, derived), saved=datetime.now(UTC).date().isoformat(), version=__version__)
    try:
        path.mkdir(parents=True, exist_ok=True)
        if made.model is not None:
            _keep_meshes(made.model, base_dir, path)
        drawn = {PICTURE: picture} if picture else {}
        _write(path, {SCENARIO: scenario_text(scenario).encode("utf-8")} | drawn | {FACTS: _facts_text(satellite)})
        if not picture:
            (path / PICTURE).unlink(missing_ok=True)  # the old one shows another satellite
    except OSError as exc:
        if replaces is None:
            shutil.rmtree(path, ignore_errors=True)
        raise OwnSatelliteError(f"The satellite could not be saved in {path}: {exc.strerror or exc}") from exc
    return satellite


def describe(satellite: OwnSatellite, name: str, kind: str, description: str) -> OwnSatellite:
    """``satellite`` with another name, kind and description. Its folder
    stays, and with it the name that its new spacecraft get."""
    if problem := name_problem(name):
        raise OwnSatelliteError(problem)
    changed = copy.copy(satellite)
    for attribute, value in (("name", name.strip()), ("kind", kind), ("description", description.strip())):
        object.__setattr__(changed, attribute, value)
    try:
        _write(satellite.folder, {FACTS: _facts_text(changed)})
    except OSError as exc:
        raise OwnSatelliteError(f"The satellite could not be changed: {exc.strerror or exc}") from exc
    return changed


def delete(satellite: OwnSatellite) -> None:
    """Delete ``satellite`` with its files. Scenarios that were saved with
    it have their own copy of everything and stay as they are."""
    if satellite.folder.parent != folder():
        raise OwnSatelliteError(f"{satellite.folder} is not in the gallery's folder")
    try:
        (satellite.folder / FACTS).unlink(missing_ok=True)  # first: what is left of it is no satellite
        shutil.rmtree(satellite.folder)
    except OSError as exc:
        raise OwnSatelliteError(f"The satellite could not be deleted: {exc.strerror or exc}") from exc


def place_in_scenario(path: Path) -> Path | None:
    """Where a saved scenario has its copy of ``path``, a mesh file in
    :func:`folder` (``meshes/...``); None for any other file."""
    try:
        parts = path.resolve().relative_to(folder().resolve()).parts
    except (OSError, ValueError):
        return None
    return Path(*parts[1:]) if len(parts) > 2 and parts[1] == MESHES else None
