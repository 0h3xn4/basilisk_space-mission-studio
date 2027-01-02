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
"""The New Firmware Test wizard's model (slice FIL-10, decisions FW-1 to
FW-7): what a scenario offers to test, the starter files, and the new
project. The GUI (``gui.firmware_wizard``) only shows and asks.

* :func:`choices` -- design section 5.2, step 1: the attitude flight
  software of each spacecraft that can be exported, empty or complete in C
  (decision CFT-2), or its control law alone (decision CTL-9), the reaction wheel
  interface for each wheel, or for all wheels of a spacecraft, and the
  magnetorquer interface for its torque rods (slice FIL-30) and the thruster
  valve interface for its thrusters (slice FIL-31).
* :func:`starter_files` and :func:`write_starter` -- step 2: the
  interface header, a stub that compiles and a ``README.md`` (for the
  attitude flight software: the export's ``fsw_adapter.c``, or a complete
  flight software; for a control law: ``control_law.c``, a law that works); an existing
  file is never overwritten.
* :func:`new_project` -- steps 3 and 4: the project, with an id of its
  own, checked as the scenario checks it.
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, replace
from pathlib import Path

from ..schema import firmware as firmware_schema
from ..schema.attitude_controllers import MODES_WITH_OWN_CONTROLLER

#: The interfaces the wizard offers for a device, newest version first (decision FW-1).
DEVICE_INTERFACES = (("reaction_wheel", 1, "Reaction wheel, version 1"),)
#: The interfaces the wizard offers for a group of a spacecraft's actuators driven as one device: the torque
#: rods (slice FIL-30), the thrusters (slice FIL-31) and the sensors (slice FIL-32); by their kind.
GROUP_INTERFACES = {"magnetic_torque_rod": (("magnetorquer", 1, "Magnetorquer, version 1"),),
                    "thruster": (("thruster_valve", 1, "Thruster valves, version 1"),),
                    "coarse_sun_sensor": (("sun_sensor", 1, "Sun sensors, version 1"),),
                    "magnetometer": (("magnetometer", 1, "Magnetometer, version 1"),),
                    "imu": (("imu", 1, "IMU, version 1"),),
                    "star_tracker": (("star_tracker", 1, "Star tracker, version 1"),),
                    "power": (("power", 1, "Power control, version 1"),),
                    "heater": (("heater", 1, "Heater control, version 1"),),
                    "data_handling": (("data_handling", 1, "Data handling, version 1"),)}

#: The starter that is a complete flight software in C (decision CFT-2), as :attr:`Choice.starter`.
COMPLETE = "complete"


@dataclass(frozen=True)
class Choice:
    """One thing to test: its label, interface, spacecraft and devices
    (empty: each wheel; the attitude flight software has none)."""

    label: str
    kind: str
    version: int
    spacecraft: str
    devices: tuple[str, ...] = ()
    starter: str = ""  # COMPLETE: files that fly the spacecraft, in place of an empty adapter

    @property
    def is_attitude(self) -> bool:
        """It runs on the spacecraft: the attitude flight software, or its control law."""
        return self.kind in (firmware_schema.ATTITUDE_FSW, firmware_schema.CONTROL_LAW)

    @property
    def is_control_law(self) -> bool:
        return self.kind == firmware_schema.CONTROL_LAW


def choices(scenario) -> list[Choice]:
    """What the scenario offers (decision FW-1): per spacecraft, its
    attitude flight software, empty or complete (:func:`missing_for_complete`),
    and its control law when it can be exported, then each wheel
    interface for all its wheels and for each wheel, then the magnetorquer
    interface for its 1 to 3 torque rods and the thruster valve interface
    for its 1 to 8 thrusters."""
    from ..fsw_export import flight_software_starter
    from ..fsw_export.capture import CaptureError, check_exportable

    found = []
    for spacecraft in scenario.spacecraft:
        try:
            check_exportable(scenario, spacecraft.name)
        except CaptureError:
            pass
        else:
            found.append(Choice(f"{spacecraft.name}: attitude flight software", firmware_schema.ATTITUDE_FSW, 1,
                                spacecraft.name))
            if not flight_software_starter.missing(spacecraft):
                found.append(Choice(f"{spacecraft.name}: complete flight software in C", firmware_schema.ATTITUDE_FSW, 1,
                                    spacecraft.name, starter=COMPLETE))
            if spacecraft.fsw_mode not in MODES_WITH_OWN_CONTROLLER:
                found.append(Choice(f"{spacecraft.name}: control law in C", firmware_schema.CONTROL_LAW, 1,
                                    spacecraft.name))
        wheels = [a.name for a in spacecraft.actuators if a.kind == "reaction_wheel"]
        for kind, version, title in DEVICE_INTERFACES if wheels else ():
            if len(wheels) > 1:
                found.append(Choice(f"{spacecraft.name}: {title}, all {len(wheels)} wheels", kind, version,
                                    spacecraft.name))
            found += [Choice(f"{spacecraft.name}: {title}, {name}", kind, version, spacecraft.name, (name,))
                      for name in wheels]
        found += _group_choices(spacecraft)
    return found


def missing_for_complete(scenario, spacecraft_name: str) -> list[str]:
    """What the spacecraft lacks for the complete flight software in C."""
    from ..fsw_export import flight_software_starter

    return flight_software_starter.missing(next(sc for sc in scenario.spacecraft if sc.name == spacecraft_name))


def choices_of(scenario, project) -> list[Choice]:
    """The starters that fit ``project``, a project of the scenario: one, or
    for the attitude flight software of a spacecraft with the hardware two."""
    found = {}  # by starter: the wheels of a spacecraft are also offered together, with the same files
    for choice in choices(scenario):
        if ((choice.spacecraft, choice.kind, choice.version)
                == (project.spacecraft, project.interface.kind, project.interface.version)
                and choice.devices in ((), tuple(project.devices))):
            found.setdefault(choice.starter, replace(choice, devices=tuple(project.devices)))
    return list(found.values())


def _group_choices(spacecraft) -> list[Choice]:
    """The group interfaces for the spacecraft's torque rods, thrusters,
    sensors, power section, heaters and data store."""
    found = []
    for group in firmware_schema.DEVICE_GROUPS.values():
        count = group.count(spacecraft)
        if not 1 <= count <= group.maximum:
            continue
        what = f"{count} {group.unit}{'s' if count > 1 else ''}"
        if group.collection == "power":
            what = "battery and solar array"
        elif group.maximum == 1:  # the one sensor by its name
            what = next(u.name for u in getattr(spacecraft, group.collection) if u.kind == group.actuator)
        found += [Choice(f"{spacecraft.name}: {title}, {what}", kind, version, spacecraft.name)
                  for kind, version, title in GROUP_INTERFACES[group.actuator]]
    return found


def _readme(choice: Choice, names: list[str]) -> str:
    lines = [f"# {choice.label}", "",
             "Starter files written by SpaceMissionStudio's New Firmware Test wizard. " +
             ("They build and fly the spacecraft as they are:" if choice.is_control_law else
              "They build and run, but do nothing yet:"), ""]
    lines += [f"- `{name}`" for name in names if name != "README.md"]
    if choice.is_control_law:
        lines += ["", "Change `control_law.c`: it is the one file that you write. `control_law.h` has every value that "
                      "your law gets and the torque that it gives. Keep that file as it is, because the app writes its "
                      "own copy into each build.",
                  "", "The app keeps the pointing mode, the sensors and the commands to the wheels or thrusters. Build "
                      "the project on Software › Firmware. Then compare it with other controllers on Attitude › "
                      "Controller test, or fly the whole mission with Run in SIL mode."]
    elif choice.is_attitude:
        lines += ["", "Fill in `fsw_init`, `fsw_reset` and `fsw_step` in `fsw_adapter.c` (the export's "
                      "`ADAPTER_GUIDE.md` tells how), then build it on Software › Firmware and fly it with Run in "
                      "SIL mode."]
    else:
        lines += ["", "Replace the bodies in the stub with your firmware, or call your own functions from them. The "
                      "header is the interface; the app writes its own copy into each build, so keep this one as "
                      "it is. Build and test it on Software › Firmware."]
    lines += ["", "The code runs on your computer with your rights. The app isolates the process and limits its "
                  "memory, but it does not stop the code from reading or writing your files. Build only code that "
                  "you trust.", ""]
    return "\n".join(lines)


def starter_files(choice: Choice, capture=None, scenario=None) -> dict[str, str]:
    """The starter files of ``choice`` by name (decision FW-3). The
    attitude flight software needs ``capture`` (its ports), a control law
    and a complete flight software ``scenario`` too (their gains)."""
    if choice.is_control_law:
        from ..fsw_export import sources
        from ..fsw_export.own_law import HEADER

        if capture is None or scenario is None:
            raise ValueError("the control law's starter needs the scenario and the spacecraft's ports (a capture)")
        files = {"control_law.c": law_starter(scenario, capture), "control_law.h": sources.read_text(HEADER)}
    elif choice.starter == COMPLETE:
        from ..fsw_export import flight_software_starter

        if capture is None or scenario is None:
            raise ValueError("the flight software's files need the scenario and the spacecraft's ports (a capture)")
        return flight_software_starter.files(scenario, capture)  # with a README.md of its own
    elif choice.is_attitude:
        from ..fsw_export.generate import adapter_template

        if capture is None:
            raise ValueError("the attitude flight software's starter needs the spacecraft's ports (a capture)")
        files = {"fsw_adapter.c": adapter_template(capture)}
    else:
        from ..fil import codegen
        from ..fil.interfaces import get

        interface = get(choice.kind, choice.version)
        files = {interface.header_name: codegen.header(interface),
                 f"fil_{interface.kind}_stub.c": codegen.stub(interface)}
    files["README.md"] = _readme(choice, sorted(files) + ["README.md"])
    return files


def law_starter(scenario, capture) -> str:
    """``control_law.c`` for the spacecraft of ``capture``: a law with the
    gains of the controller that it has now."""
    from ..engine.designed_controller import like
    from ..fsw_export.generate import _TEMPLATES, _comment
    from ..fsw_export.model import decode

    spacecraft = next(sc for sc in scenario.spacecraft if sc.name == capture.spacecraft)
    vehicle = next(c for c in capture.constants if c.message_type == "VehicleConfig")
    inertia = decode(capture.message_types["VehicleConfig"].layout, bytes.fromhex(vehicle.value_hex))["ISCPntB_B"]
    law = like(spacecraft, inertia)
    text = (_TEMPLATES / "control_law.c").read_text(encoding="utf-8")
    limit = max(math.radians(value) for value in law.integral_limit_deg_s)  # [rad*s]
    values = {"SPACECRAFT": _comment(capture.spacecraft), "LIMIT": _c_number(limit), "KP": _c_list(law.kp),
              "KD": _c_list(law.kd), "KI": _c_list(law.ki)}
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    return text


def _c_number(value: float) -> str:
    text = f"{float(value):.6g}"
    return text if any(mark in text for mark in ".en") else f"{text}.0"


def _c_list(values) -> str:
    return ", ".join(_c_number(v) for v in values)


def write_starter(folder: Path, files: dict[str, str]) -> tuple[list[str], list[str]]:
    """Write ``files`` into ``folder`` (created), never over a file that is
    there (decision FW-3): the names written, and the names kept."""
    folder.mkdir(parents=True, exist_ok=True)
    written, kept = [], []
    for name, text in files.items():
        target = folder / name
        if target.exists():
            kept.append(name)
            continue
        with open(target, "x", encoding="utf-8", newline="\n") as handle:  # "x": never over a file
            handle.write(text)
        written.append(name)
    return written, kept


def code_files(folder: Path) -> list[tuple[str, int]]:
    """The ``.c`` and ``.h`` files in ``folder`` (step 2's list), with
    their size, as the build's snapshot sees them."""
    from .build import left_out

    root = folder.resolve()
    if not root.is_dir():
        return []
    return [(p.relative_to(root).as_posix(), p.stat().st_size) for p in sorted(root.rglob("*"))
            if p.is_file() and p.suffix in (".c", ".h") and not left_out(p.relative_to(root))]


def _project_id(choice: Choice, taken: set[str]) -> str:
    if choice.is_control_law:
        text = f"{choice.spacecraft}-control-law"
    elif choice.is_attitude:
        text = f"{choice.spacecraft}-fsw"
    elif choice.kind in firmware_schema.DEVICE_GROUPS:
        text = f"{choice.spacecraft}-{firmware_schema.DEVICE_GROUPS[choice.kind].device.replace('_', '-')}"
    else:
        text = f"{choice.spacecraft}-{choice.devices[0] if choice.devices else ''}"
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-.")[:56] or "firmware"
    candidate, n = base, 2
    while candidate in taken:
        candidate, n = f"{base}-{n}", n + 1
    return candidate


def new_project(scenario, scenario_path, choice: Choice, folder: Path, *, name: str = "",
                entry: tuple[str, str, str] = ("", "", ""), include_dirs: tuple[str, ...] = (),
                defines: dict | None = None, c_standard: str = "c11"):
    """The scenario's firmware section with the new project added (a copy;
    decision FW-5), checked as the scenario checks it: raises
    ``ScenarioValidationError`` with the reason."""
    section = copy.deepcopy(scenario.firmware) or firmware_schema.FirmwareConfig()
    taken = {p.id for p in section.projects}
    entry_config = firmware_schema.EntryConfig(*entry)
    source = firmware_schema.SourceConfig(folder=firmware_schema.folder_text(folder, scenario_path),
                                          entry=entry_config, include_dirs=list(include_dirs),
                                          defines=dict(defines or {}), c_standard=c_standard)
    project = firmware_schema.FirmwareProject(
        id=_project_id(choice, taken), name=name or choice.label, spacecraft=choice.spacecraft, source=source,
        interface=firmware_schema.InterfaceRef(choice.kind, choice.version), devices=list(choice.devices))
    section.projects.append(project)
    section.validate(scenario)
    return section, project
