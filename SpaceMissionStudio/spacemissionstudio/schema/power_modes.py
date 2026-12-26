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
"""The Mission Sequence's power mode steps (System Budget Studio merge,
phase 2, decision B-28): an ``assignment`` whose target is
``<spacecraft>.power.mode`` puts the spacecraft in the system mode its
``value`` names, a mode of its ``budgets.modes``. From then on the run's
bus load is that mode's (``engine.power_modes``).

Without Basilisk or the GUI, like the rest of the schema.
"""

from __future__ import annotations

TARGET_CONTROLLER, TARGET_PARAMETER = "power", "mode"


def mode_target(spacecraft: str) -> str:
    """The ``assignment.target`` that sets ``spacecraft``'s system mode."""
    return f"{spacecraft}.{TARGET_CONTROLLER}.{TARGET_PARAMETER}"


def target_spacecraft(target) -> str | None:
    """The spacecraft whose system mode ``target`` sets; None for another
    target."""
    if not isinstance(target, str):
        return None
    name, _dot, rest = target.partition(".")
    return name if rest == f"{TARGET_CONTROLLER}.{TARGET_PARAMETER}" else None


def mode_steps(commands, path: str = "mission_sequence", enabled_only: bool = False) -> list:
    """``(item path, spacecraft, command)`` of every step of ``commands``
    and their children that sets a system mode, in the order they are
    written; with ``enabled_only``, only those that can run."""
    found = []
    for i, command in enumerate(commands):
        if enabled_only and not command.enabled:
            continue
        item = f"{path}[{i}]"
        if command.kind == "assignment":
            name = target_spacecraft(command.params.get("target"))
            if name is not None:
                found.append((item, name, command))
        found += mode_steps(command.children, f"{item}.children", enabled_only)
    return found


def modes_used(scenario, spacecraft) -> list[str]:
    """The system modes ``spacecraft`` can be in during the run: the one it
    starts in, then each one an enabled step sets, without repeats. Empty
    when the run does not follow the budget."""
    run = spacecraft.budgets.run if spacecraft.budgets is not None else None
    if run is None:
        return []
    names = [run.initial_mode]
    for _path, name, command in mode_steps(scenario.mission_sequence, enabled_only=True):
        value = command.params.get("value")
        if name == spacecraft.name and value not in names:
            names.append(value)
    return names


def power_mode_errors(scenario) -> list[str]:
    """What is wrong with the Mission Sequence's power mode steps: a
    spacecraft whose run does not follow its budget, or a value that is not
    one of its system modes. A step for a spacecraft there is not is left to
    the reference check."""
    spacecraft = {sc.name: sc for sc in scenario.spacecraft}
    errors = []
    for path, name, command in mode_steps(scenario.mission_sequence):
        sc = spacecraft.get(name)
        if sc is None:
            continue
        if sc.budgets is None or sc.budgets.run is None:
            errors.append(f"{path}: assignment.target {command.params['target']!r}: the run of {name} does not follow "
                          "its power budget; set its system mode at the start first (budgets.run)")
            continue
        modes = [mode.name for mode in sc.budgets.modes]
        value = command.params.get("value")
        if value not in modes:
            errors.append(f"{path}: assignment.value {value!r} is not a system mode of {name} ({', '.join(modes)})")
    return errors


def rename_mode(commands, spacecraft: str, old: str, new: str) -> int:
    """Every step that puts ``spacecraft`` in the system mode ``old`` names
    ``new`` instead; how many there were."""
    steps = [command for _path, name, command in mode_steps(commands)
             if name == spacecraft and command.params.get("value") == old]
    for command in steps:
        command.params["value"] = new
    return len(steps)


def renamed_mode(before, after) -> tuple[str, str] | None:
    """(old, new) name when the budgets sections ``before`` and ``after``
    differ by the name of one system mode; None otherwise."""
    if before is None or after is None or len(before.modes) != len(after.modes):
        return None
    changed = [(old.name, new.name) for old, new in zip(before.modes, after.modes) if old.name != new.name]
    return changed[0] if len(changed) == 1 else None
