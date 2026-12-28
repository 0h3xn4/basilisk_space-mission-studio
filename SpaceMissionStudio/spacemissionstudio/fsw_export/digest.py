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

"""The configuration hash that tells whether an export is stale.

It covers exactly the scenario settings ``engine.fsw`` builds the flight
software from, for one spacecraft, plus the export format and Basilisk
revision. Changing an orbit, a duration or another spacecraft leaves an
export current; changing a gain, a pointing mode, an actuator or the
inertia makes it stale. ``tests/test_fsw_export.py`` checks both
directions field by field.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, is_dataclass

from .catalog import BASILISK_REVISION

# Bumped when the generated package changes in a way that needs a re-export.
EXPORT_FORMAT_VERSION = 1

_SPACECRAFT_FIELDS = ("fsw_mode", "fsw_params", "control_params", "actuators", "inertia_kg_m2", "solar_arrays",
                      "magnetic_momentum_management", "momentum_dumping", "comms_pointing")
_SENSOR_KINDS = ("coarse_sun_sensor",)  # the only sensors the exported chain reads configuration from (CSSConfig)


def _plain(value):
    if is_dataclass(value):
        return {k: _plain(v) for k, v in asdict(value).items()}
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, float):
        return repr(value)  # exact
    return value


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def fsw_config_parts(scenario, spacecraft_name: str) -> dict:
    """``{setting group: 16 hex digits}`` -- what :func:`fsw_config_digest`
    hashes, kept per group so a stale export can say what changed. Raises
    ``KeyError`` for an unknown spacecraft."""
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == spacecraft_name), None)
    if spacecraft is None:
        raise KeyError(spacecraft_name)
    content = {
        "export format": EXPORT_FORMAT_VERSION,
        "Basilisk revision": BASILISK_REVISION,
        "dynamics step": _plain(float(scenario.sim_settings.dynamics_task_rate_s)),
        "central body": scenario.gravity.central_body,
        "coarse sun sensors": [_plain(s) for s in spacecraft.sensors if s.kind in _SENSOR_KINDS],
    }
    if scenario.sim_settings.separate_task(scenario.sim_settings.fsw_task_rate_s):
        # Only when it has a rate of its own (decision TRATE-4): an export made before the rates existed
        # stays current.
        content["flight software rate"] = _plain(float(scenario.sim_settings.fsw_task_rate_s))
    content.update({name: _plain(getattr(spacecraft, name)) for name in _SPACECRAFT_FIELDS})
    for name in ("hinged_segments", "sliding_segments"):  # they are in the exported inertia; only when set, as the rate
        if getattr(spacecraft, name, None):
            content[name] = _plain(getattr(spacecraft, name))
    if spacecraft.flight_software is not None and not spacecraft.flight_software.empty:
        content["flight software modules"] = _plain(spacecraft.flight_software)  # only when set, as the rate
    return {name: hashlib.sha256(_canonical(value).encode()).hexdigest()[:16] for name, value in content.items()}


def fsw_config_digest(scenario, spacecraft_name: str) -> str:
    """64 hex digits over :func:`fsw_config_parts`; raises ``KeyError`` for
    an unknown spacecraft."""
    return hashlib.sha256(_canonical(fsw_config_parts(scenario, spacecraft_name)).encode()).hexdigest()


def changed_parts(old: dict, new: dict) -> list:
    """The setting groups whose hash differs, in a stable order."""
    return sorted(name for name in set(old) | set(new) if old.get(name) != new.get(name))
