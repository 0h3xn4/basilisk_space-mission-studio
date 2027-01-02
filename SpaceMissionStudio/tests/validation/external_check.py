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
"""The comparison step of the external validation (docs/validation.md).

Each test reads a stored reference (:func:`reference`) and gives its largest
difference to :func:`agrees`, which checks it against the tolerance. With
``SMS_VALIDATION_RESULTS`` set to a file, the measured differences are added
to it as JSON lines; ``compliance/tools/build_validation_report.py`` makes
the page from them."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data" / "validation" / "external"
TOOL = Path(__file__).resolve().parents[2]


def reference(name: str) -> dict:
    """The stored reference ``name``: its ``inputs`` and ``results``."""
    read = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    _note({"program": read["program"]})
    return read


def _note(line: dict) -> None:
    """Add a line to the results that the page is made from, if they are asked for."""
    path = os.environ.get("SMS_VALIDATION_RESULTS")
    if path:
        with open(path, "a", encoding="utf-8") as out:
            out.write(json.dumps({**line, "test": os.environ.get("PYTEST_CURRENT_TEST", "").rsplit(" ", 1)[0]}) + "\n")


def worst(ours, theirs, relative: bool = False) -> float:
    """The largest difference of two sets of numbers: of the vectors'
    lengths for rows of three, else of the numbers. With ``relative``, as a
    fraction of the reference's largest value."""
    a, b = np.asarray(ours, float), np.asarray(theirs, float)
    assert a.shape == b.shape, f"{a.shape} against {b.shape}"
    assert np.isfinite(a).all() and np.isfinite(b).all()
    difference = np.linalg.norm(a - b, axis=-1) if a.ndim == 2 and a.shape[1] == 3 else np.abs(a - b)
    return float(difference.max() / np.abs(b).max() if relative else difference.max())


def agrees(case: str, quantity: str, difference: float, tolerance: float, unit: str, program: str = "") -> None:
    """Check one measured difference of a case against its tolerance, and keep it for the page, with the ``program`` it is
    compared with where no :func:`reference` names it."""
    difference = float(difference)
    _note({"case": case, "quantity": quantity, "difference": difference, "tolerance": tolerance, "unit": unit})
    if program:
        _note({"program": program})
    print(f"{case} {quantity}: {difference:.4g} {unit} (tolerance {tolerance:g} {unit})")
    assert difference <= tolerance, f"{case}: {quantity} is {difference:.4g} {unit} off, more than {tolerance:g} {unit}"


def scenario(**changes):
    """The app's two-body scenario (one spacecraft, Earth as a point mass)
    with ``changes`` made by dotted path, such as
    ``{"gravity.central_body": "moon"}`` (``sat.`` is the spacecraft)."""
    from spacemissionstudio.schema import load_scenario

    made = load_scenario(TOOL / "spacemissionstudio" / "scenarios" / "two_body_validation.json")
    change(made, changes)
    return made


def change(made, changes: dict) -> None:
    for path, value in changes.items():
        target, parts = made, path.split(".")
        if parts[0] == "sat":
            target, parts = made.spacecraft[0], parts[1:]
        for part in parts[:-1]:
            target = getattr(target, part)
        assert hasattr(target, parts[-1]), path
        setattr(target, parts[-1], value)


def cartesian(r_km, v_km_s) -> dict:
    return {"sat.orbit.type": "cartesian", "sat.orbit.position_km": list(r_km), "sat.orbit.velocity_km_s": list(v_km_s)}


def fly(made):
    """Run a scenario as the app does; its results."""
    from spacemissionstudio.engine.service import SimulationService

    return SimulationService(made).run()


def series(result, name: str):
    """The times [s] and the values of a series."""
    found = result.series[name]
    return np.asarray(found.time_s, float), np.asarray(found.data, float)


def at(times, values, wanted):
    """The values at the samples nearest to the wanted times, which must be samples of the run (1 ms)."""
    index = np.clip(np.searchsorted(times, np.asarray(wanted) - 1e-6), 0, len(times) - 1)
    assert np.abs(times[index] - wanted).max() < 1e-3, "the run has no sample at a reference time"
    return values[index]


def normal(case: str, samples, spread: float) -> None:
    """Each column is normal with zero mean and this spread, by R's limits for so many samples (see noise in r_refs.py)."""
    limits = reference("r_noise")["results"]
    for column in np.asarray(samples)[:_samples()].T:
        ratio = float(np.std(column, ddof=1)) / spread
        agrees(case, "spread of the noise over its setting, less 1", abs(ratio - 1.0), limits["spread"][1] - 1.0, "-")
        agrees(case, "mean of the noise in units of its spread", abs(float(np.mean(column))) / spread,
               ratio * limits["mean"][0], "-")
        below(case, column, [q * spread for q in limits["quantiles"]])


def below(case: str, column, deciles) -> None:
    """As many of the samples as R allows lie below each tenth of a distribution."""
    limits = reference("r_noise")["results"]
    assert len(column) == _samples()
    found = [int(np.sum(np.asarray(column) < q)) for q in deciles]
    outside = [max(low - n, n - high, 0) for n, low, high in zip(found, limits["fewest"], limits["most"], strict=True)]
    agrees(case, "samples outside the limits at the deciles", max(outside), 0, "samples")


def _samples() -> int:
    return int(reference("r_noise")["inputs"]["samples"])
