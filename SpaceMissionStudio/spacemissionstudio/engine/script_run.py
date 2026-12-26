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
"""How the app runs the scenario of an exported script (release R3,
slices TR-R3-15 and TR-R3-16, decision TR-132).

The script's ``build_basilisk()`` shows the calls of the build; the app's
runner (``api.run``) then runs the same values (decision TR-115). This
module says what that runner does with them, from the scenario alone:
:func:`run_plan` gives the run loop (one run, segments of a long run,
the re-entry checks) and :func:`sequence_outline` the mission sequence
as Python control flow. The script prints both with ``--plan``, and the
run loop before it runs. Neither needs Basilisk.
"""

from __future__ import annotations

from ..config import registry
from ..schema.command import Command, runs_sequence
from . import long_run

# The keys of a command's parameters that the outline does not repeat.
_NOT_SHOWN = frozenset({"code", "condition"})


def run_plan(scenario) -> list[str]:
    """The run loop that the app's runner makes for ``scenario``, one
    sentence a line: what runs (the mission sequence, one run, or a long
    run in segments), the re-entry checks, the recording, and what the
    script leaves out."""
    settings = scenario.sim_settings
    lines = []
    commands = [command for command in scenario.mission_sequence if command.enabled]
    if runs_sequence(scenario.mission_sequence):
        lines.append(f"The mission sequence runs its {len(commands)} commands in order "
                     "(engine.mission_engine.MissionEngine); a propagate command runs the simulation "
                     "to its stop condition, so sim_settings.duration_days is not used.")
    elif long_run.needs_segments(scenario):
        lengths_s = long_run.segment_lengths_s(scenario)  # [s]
        lines.append(f"A run of {settings.duration_days:g} days in {len(lengths_s)} segments of at most "
                     f"{long_run.SEGMENT_DAYS:g} days (engine.long_run): each segment is a new build that "
                     "starts from the state where the one before stopped; the series are joined.")
        lines.append("Segment lengths [s]: " + ", ".join(f"{length:g}" for length in lengths_s) + ".")
    else:
        stop_s = settings.duration_days * 86400.0  # [s]
        lines.append(f"One run of {settings.duration_days:g} days: ConfigureStopTime({stop_s:g} s), then "
                     "ExecuteSimulation().")
    drag = [spacecraft.name for spacecraft in scenario.spacecraft if spacecraft.enable_drag]
    if drag:
        def rule(name: str):
            return registry.value(f"dynamics.{name}", scenario)

        lines.append(f"With drag ({', '.join(drag)}), the run stops every {rule('reentry_check_s'):g} s "
                     f"(every {rule('reentry_near_check_s'):g} s once a perigee is below "
                     f"{rule('reentry_near_perigee_km'):g} km) to check for re-entry, and ends when a spacecraft "
                     f"is below {rule('reentry_altitude_km'):g} km (parameters dynamics.reentry_*).")
    interval = (f"every {settings.record_interval_s:g} s" if settings.record_interval_s > 0.0
                else "every dynamics step")
    lines.append(f"The recorders sample {interval} (sim_settings.record_interval_s); the app's "
                 "post-processing makes the series and writes one CSV per series and provenance.json "
                 "to the output folder.")
    lines.append("Live probes are left out: they feed the app's live view only.")
    return lines


def sequence_outline(commands: list[Command], indent: str = "") -> list[str]:
    """``commands`` (a mission sequence) as Python control flow: one call
    per command with its parameters, ``if`` and ``while`` with their
    conditions and bodies, a script block with its code. A disabled
    command is a comment."""
    lines = []
    for command in commands:
        label = f"  # {command.label}" if command.label else ""
        if not command.enabled:
            lines.append(f"{indent}# {command.kind} (disabled){label}")
            continue
        if command.kind in ("if", "while"):
            lines.append(f"{indent}{command.kind} {command.params.get('condition', '')}:{label}")
            lines += sequence_outline(command.children, indent + "    ") or [f"{indent}    pass"]
            continue
        if command.kind == "script_block":
            lines.append(f"{indent}# script block{label}")
            lines += [f"{indent}{line}" if line.strip() else "" for line in
                      str(command.params.get("code", "")).splitlines()]
            continue
        arguments = ", ".join(f"{key}={value!r}" for key, value in command.params.items() if key not in _NOT_SHOWN)
        lines.append(f"{indent}{command.kind}({arguments}){label}")
    return lines
