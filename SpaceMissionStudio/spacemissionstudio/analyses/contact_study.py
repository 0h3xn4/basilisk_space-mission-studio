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
"""A contact study of a scenario and its numbers as text
(``engine.contact``, decisions MB-19 to MB-24): for Scenario › Contact, the
command ``contact`` and the CSV file."""

from __future__ import annotations

import csv
import io

import numpy as np

from ..engine.contact import ContactError, ContactResult, set_up, simulate

__all__ = ["CHANNELS", "LIMITS", "ContactError", "channel", "contact_study", "csv_text", "summary_rows"]

#: What a study leaves out, on the page and in the command's output.
LIMITS = ("A contact study is not a full run. Each spacecraft is one rigid body with its dry mass. It has no reaction "
          "wheels, thrusters, magnetic rods, propellant, moving arms or panels, flight software, drag or orbit. A shape "
          "is the convex hull of a part of the 3D model, so a hollow part is filled.")

#: The courses that the page draws: the key, the name with its unit.
CHANNELS = (("force", "Force [N]"), ("gap", "Distance [m]"), ("speed", "Speed [m/s]"),
            ("misalignment", "Misalignment [deg]"), ("rate", "Rate [deg/s]"))


def contact_study(scenario, name: str, base_dir=None, stop=None) -> ContactResult:
    """Run the contact study ``name`` of ``scenario``. Raises
    :class:`ContactError` with the reason when it cannot run."""
    study = next((study for study in scenario.contact_studies if study.name == name), None)
    if study is None:
        raise ContactError(f"the scenario has no contact study {name!r}")
    base_dir = base_dir if base_dir is not None else getattr(scenario, "_base_dir", None)
    return simulate(set_up(study, scenario, base_dir), stop)


def channel(result: ContactResult, key: str) -> np.ndarray:
    """One of :data:`CHANNELS` over ``result.t_s``; the rate is that of the
    last spacecraft of the study."""
    return {"force": lambda: np.linalg.norm(result.force_n, axis=1), "gap": lambda: result.gap_m,
            "speed": lambda: result.speed_m_s, "misalignment": lambda: result.misalignment_deg,
            "rate": lambda: np.linalg.norm(result.omega_deg_s[-1], axis=1)}[key]()


def summary_rows(result: ContactResult) -> list[tuple[str, str, str]]:
    """``(label, value, unit)`` of what the study comes to."""
    ground = not result.study.docking
    rows = [("First touch", "none" if result.first_touch_s is None else f"{result.first_touch_s:.4g}",
             "" if result.first_touch_s is None else "s"),
            ("Touches", str(result.touches), ""),
            ("Largest contact force", f"{result.peak_force_n:.4g}", "N"),
            ("Contact impulse", f"{result.impulse_n_s:.4g}", "N·s")]
    if not ground and result.study.latch:
        rows.append(("Ports joined", "no" if result.joined_at_s is None else f"{result.joined_at_s:.4g}",
                     "" if result.joined_at_s is None else "s"))
        rows += [("Largest force of the latch", f"{result.peak_latch_n:.4g}", "N")] if result.joined_at_s is not None else []
    what = "Height at the end" if ground else "Distance of the ports at the end"
    rows += [("Least distance of the ports" if not ground else "Least height", f"{float(result.gap_m.min()):.4g}", "m"),
             (what, f"{float(result.gap_m[-1]):.4g}", "m"),
             ("Speed at the end", f"{float(result.speed_m_s[-1]):.4g}", "m/s")]
    rows += [(f"Rate of {name} at the end", f"{float(np.linalg.norm(rate[-1])):.4g}", "deg/s")
             for name, rate in zip(result.names, result.omega_deg_s)]
    return rows


def csv_text(result: ContactResult) -> str:
    """The course of every step as CSV, with the units in the heads."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    heads, columns = ["time [s]"], [result.t_s]
    for index, name in enumerate(result.names):
        for axis, values in zip("xyz", result.r[index].T):
            heads.append(f"{name} position {axis} [m]")
            columns.append(values)
        for axis, values in zip("xyz", result.omega_deg_s[index].T):
            heads.append(f"{name} rate {axis} [deg/s]")
            columns.append(values)
    for axis, values in zip("xyz", result.force_n.T):
        heads.append(f"force {axis} on {result.names[-1]} [N]")
        columns.append(values)
    for head, values in (("distance [m]", result.gap_m), ("misalignment [deg]", result.misalignment_deg),
                         ("speed [m/s]", result.speed_m_s)):
        heads.append(head)
        columns.append(values)
    writer.writerow(heads)
    writer.writerows([f"{float(value):.10g}" for value in row] for row in zip(*columns))
    return out.getvalue()
