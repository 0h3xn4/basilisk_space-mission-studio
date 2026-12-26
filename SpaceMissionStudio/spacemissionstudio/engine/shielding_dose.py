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
"""The dose that protons and electrons leave behind an aluminium shield,
from their spectrum: the method and the tables of NIST's SHIELDOSE-2
(S. M. Seltzer, NISTIR 5477, 1994).

**The tables** (``data/radiation/protbas2.txt`` and ``elbrbas2.txt``, NIST;
``scripts/build_shielding_data.py`` writes them) hold, for particles of one
energy that come from all directions onto a thick aluminium slab, the dose
at each depth: for protons from their stopping powers and ranges (ICRU 49),
for electrons and the X-rays they make (bremsstrahlung) from NIST's Monte
Carlo program ETRAN. More tables turn the dose in aluminium into the dose
in a small piece of another material (:data:`MATERIALS`), and that in a
thick slab into that at the back of a slab as thin as the shield.

**The method** (:func:`depth_dose`) is NIST's: natural cubic splines or
straight lines through the same logarithms, so that a spectrum gives the
dose that NIST's program gives (``tests/test_shielding_dose.py`` holds
its results). Two steps are the app's own:

- the spectrum is the integral one, the fluence above each energy, as a
  belt map has it, and is followed exactly: between two energies its
  logarithm is linear in the energy, as in the map. No derivative is
  fitted;
- the dose at the centre of a sphere is that of the **whole** sphere.
  NIST's program prints half of it.

**Left out** (:data:`LIMITS` says it to the user): nuclear reactions of the
protons, for which NIST's approximation is there but not recommended by
its author; any shield that is not aluminium; particles above the
spectrum's last energy (:attr:`DepthDose.fluence_beyond`).

Numpy only: no Basilisk, no Qt.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "radiation"
TABLE_FILES = {"proton": DATA_DIR / "protbas2.txt", "electron": DATA_DIR / "elbrbas2.txt"}
ALUMINIUM_DENSITY = 2.70  # [g/cm^3] as NIST's program takes it
_GY_PER_MEV_PER_G = 1.602176634e-10  # [Gy g/MeV]
GY_PER_KRAD = 10.0  # [Gy/krad]


@dataclass(frozen=True)
class Material:
    """What the dose is given in: a piece of it too small to disturb the particles."""

    label: str
    index: int  # its place in NIST's tables


MATERIALS: dict[str, Material] = {
    "silicon": Material("Silicon", 2), "silicon_dioxide": Material("Silicon dioxide", 8),
    "gallium_arsenide": Material("Gallium arsenide", 6), "aluminium": Material("Aluminium", 0),
    "graphite": Material("Graphite", 1), "lithium_fluoride": Material("Lithium fluoride", 7),
    "calcium_fluoride": Material("Calcium fluoride", 5), "water": Material("Water", 10),
    "tissue": Material("Tissue", 9), "bone": Material("Bone", 4), "air": Material("Air", 3),
}

#: The shield's shape: (its label, what it is).
GEOMETRIES: dict[str, tuple[str, str]] = {
    "sphere": ("Centre of a solid sphere", "The shield is a solid aluminium sphere of this radius, and particles come "
               "from all sides. The most dose of the three, and the usual choice"),
    "slab": ("Behind a slab", "The shield is a wide aluminium plate of this thickness. Particles come through it from "
             "one side; nothing comes from behind"),
    "medium": ("Inside a thick slab", "The place is at this depth in aluminium that goes on behind it. Particles come "
               "from one side, and some electrons are scattered back"),
}

DEPTHS = np.geomspace(1e-3, 50.0, 161)  # [g/cm^2] at which a curve is computed; the tables end at 50
MAX_THICKNESS_MM = 100.0  # [mm] of aluminium; the tables go to 185 mm, but see LIMITS on nuclear reactions
MIN_THICKNESS_MM = 0.05  # [mm] thinner, the particles below the belt maps' first energies would count
_ENERGY_CELLS = 1200  # [-] of a spectrum, equal in the logarithm of the energy

LIMITS = (
    "Shield: aluminium only, of one thickness on all sides. The other parts of the spacecraft shield too; they are "
    "not counted.",
    "Protons: their nuclear reactions, and the neutrons these make, are left out. That is a few percent of the proton "
    "dose behind 40 mm of aluminium or less, and more behind a thicker shield.",
)


class ShieldingDoseError(Exception):
    """A spectrum or a choice the tables cannot answer; carries the reason."""


# -- splines -----------------------------------------------------------------------------------------

class _Curve:
    """Piecewise cubics through the points (x (n,), y (n, m)): a natural
    spline, or straight lines. Outside x the end pieces go on, as in NIST's
    program."""

    def __init__(self, x: np.ndarray, y: np.ndarray, straight: bool = False) -> None:
        self.x = np.asarray(x, dtype=float)
        self.y = np.asarray(y, dtype=float).reshape(len(self.x), -1)
        step = np.diff(self.x)
        slope = np.diff(self.y, axis=0) / step[:, None]
        second = np.zeros_like(self.y)
        if not straight:
            matrix = np.diag(2.0 * (step[:-1] + step[1:])) + np.diag(step[1:-1], 1) + np.diag(step[1:-1], -1)
            second[1:-1] = np.linalg.solve(matrix, 6.0 * np.diff(slope, axis=0))
        h = step[:, None]
        self.b = slope - h * (2.0 * second[:-1] + second[1:]) / 6.0
        self.c = 0.5 * second[:-1]
        self.d = np.diff(second, axis=0) / (6.0 * h)

    def _piece(self, at: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        k = np.clip(np.searchsorted(self.x, at, side="right") - 1, 0, len(self.x) - 2)
        return k, at - self.x[k]

    def __call__(self, at: np.ndarray) -> np.ndarray:
        """(len(at), m): every curve at each of ``at``."""
        k, q = self._piece(np.asarray(at, dtype=float))
        q = q[:, None]
        return ((self.d[k] * q + self.c[k]) * q + self.b[k]) * q + self.y[k]

    def each(self, at: np.ndarray) -> np.ndarray:
        """(p, m): curve j at ``at[:, j]``, for ``at`` (p, m)."""
        k, q = self._piece(at)
        j = np.arange(self.y.shape[1])[None, :]
        return ((self.d[k, j] * q + self.c[k, j]) * q + self.b[k, j]) * q + self.y[k, j]

    def slopes(self) -> np.ndarray:
        """(n, m): the derivative at the points."""
        last = self.x[-1] - self.x[-2]
        return np.vstack([self.b, self.b[-1] + (2.0 * self.c[-1] + 3.0 * self.d[-1] * last) * last])


def _held(curve: _Curve, at: np.ndarray) -> np.ndarray:
    """``curve`` at ``at``, held at its end values outside its points."""
    return curve(np.clip(at, curve.x[0], curve.x[-1]))


# -- NIST's tables -------------------------------------------------------------------------------------

class _Numbers:
    """A table file: its sizes, then its numbers in order."""

    def __init__(self, path: Path) -> None:
        try:
            _title, sizes, body = path.read_text(encoding="ascii").split("\n", 2)
            self.sizes = [int(word) for word in sizes.split()]
            self._values = np.array(body.split(), dtype=float)
        except (OSError, ValueError) as exc:
            raise ShieldingDoseError(f"could not read NIST's table {path.name}: {exc}") from exc
        self._at = 0

    def take(self, *shape: int) -> np.ndarray:
        count = math.prod(shape)
        self._at += count
        if self._at > len(self._values):
            raise ShieldingDoseError("NIST's table is cut short")
        return self._values[self._at - count:self._at].reshape(shape)


class _ProtonTables:
    """PROTBAS2: over the logarithm of the energy, the range, the dose in
    aluminium at each share of the range, and each material's ratio to it."""

    def __init__(self) -> None:
        file = _Numbers(TABLE_FILES["proton"])
        ranges, neutrons, energies, depths, materials = file.sizes
        self.range = _Curve(np.log(file.take(ranges)), np.log(file.take(ranges)))
        file.take(2 * neutrons)  # the energy that goes into neutrons: not used
        self.log_energy = np.log(file.take(energies))
        self.share = file.take(depths)  # of the range
        blocks = file.take(energies, 2 + materials, depths)
        self.dose = _Curve(self.log_energy, np.log(blocks[:, 0]))  # [:, 1] is with nuclear reactions: not used
        self.ratios = blocks[:, 2:]

    def response(self, energy: np.ndarray, material: int) -> np.ndarray:
        """(energies, DEPTHS) [Gy cm^2] in a thick slab, per proton of an isotropic fluence of 1/cm^2."""
        log_energy = np.log(energy)
        reach = np.exp(self.range(log_energy)[:, 0])  # [g/cm^2]
        ratio = _held(_Curve(self.log_energy, self.ratios[:, material]), log_energy)
        curve = _Curve(self.share, (_held(self.dose, log_energy) + np.log(ratio)).T)
        at = DEPTHS[:, None] / reach[None, :]
        dose = np.where(at < self.share[-1], np.exp(curve.each(np.minimum(at, self.share[-1]))), 0.0)
        return (0.25 * _GY_PER_MEV_PER_G * energy / reach * dose).T


class _ElectronTables:
    """ELBRBAS2: the same for electrons, and for their bremsstrahlung. The
    ratios are per material and for the thick and the finite slab."""

    def __init__(self) -> None:
        file = _Numbers(TABLE_FILES["electron"])
        ranges, energies, depths, ratio_depths, x_ray_depths, x_ray_ratio_depths, materials = file.sizes
        log_range_energy = np.log(file.take(ranges))
        self.range = _Curve(log_range_energy, np.log(file.take(ranges)))
        self.x_ray_yield = _Curve(log_range_energy, np.log(file.take(ranges)))
        self.log_energy = np.log(file.take(energies))
        self.absorbed = _Curve(self.log_energy, np.log(file.take(energies)))
        self.scale = _Curve(self.log_energy, np.log(file.take(energies)))
        self.depth = np.append(file.take(depths), 2.0)  # the last one, and its dose below, are set by NIST's program
        self.ratio_depth = file.take(ratio_depths)
        self.log_x_ray_depth = np.log(file.take(x_ray_depths))
        self.log_x_ray_ratio_depth = np.log(file.take(x_ray_ratio_depths))
        blocks = file.take(energies, depths + x_ray_depths + 2 * materials * (ratio_depths + x_ray_ratio_depths))
        dose = np.column_stack([blocks[:, :depths], np.full(energies, 1e-7)])
        self.dose = _Curve(self.log_energy, np.log(dose), straight=True)
        self.x_ray = _Curve(self.log_energy, np.log(blocks[:, depths:depths + x_ray_depths]), straight=True)
        ratios = blocks[:, depths + x_ray_depths:].reshape(energies, materials, 2, ratio_depths + x_ray_ratio_depths)
        self.ratios, self.x_ray_ratios = ratios[..., :ratio_depths], ratios[..., ratio_depths:]

    def response(self, energy: np.ndarray, material: int, finite: bool) -> tuple[np.ndarray, np.ndarray]:
        """Of the electrons and of their bremsstrahlung, each (energies,
        DEPTHS) [Gy cm^2] per electron of an isotropic fluence of 1/cm^2;
        ``finite``: at the back of a slab, else in a thick one."""
        log_energy = np.log(energy)
        reach = np.exp(self.range(log_energy)[:, 0])  # [g/cm^2]
        scaled = reach * np.exp(self.scale(log_energy)[:, 0])
        side = 1 if finite else 0

        def ratio(table: np.ndarray) -> np.ndarray:
            """(depths, energies) of a ratio table, at least 0."""
            chosen = _Curve(self.log_energy, table[:, material, side], straight=True)
            return np.maximum(_held(chosen, log_energy).T, 0.0)

        at = DEPTHS[:, None] / scaled[None, :]
        curve = _Curve(self.depth, _held(self.dose, log_energy).T)
        direct = np.where(at < self.depth[-1], np.exp(curve.each(np.minimum(at, self.depth[-1]))), 0.0)
        at = np.minimum(DEPTHS[:, None] / reach[None, :], self.ratio_depth[-1])
        direct *= np.maximum(_Curve(self.ratio_depth, ratio(self.ratios)).each(at), 0.0)
        direct *= np.exp(self.absorbed(log_energy)[:, 0]) / scaled

        log_depth = np.log(DEPTHS)
        curve = _Curve(self.log_x_ray_depth, _held(self.x_ray, log_energy).T, straight=True)
        x_ray = np.exp(curve.each(log_depth[:, None] - np.log(reach)[None, :]))
        curve = _Curve(self.log_x_ray_ratio_depth, ratio(self.x_ray_ratios), straight=True)
        x_ray *= np.maximum(curve(np.minimum(log_depth, self.log_x_ray_ratio_depth[-1])), 0.0)
        x_ray *= np.exp(self.x_ray_yield(log_energy)[:, 0]) / reach
        unit = 0.25 * _GY_PER_MEV_PER_G * energy
        return (unit * direct).T, (unit * x_ray).T


@functools.lru_cache(maxsize=1)
def _proton_tables() -> _ProtonTables:
    return _ProtonTables()


@functools.lru_cache(maxsize=1)
def _electron_tables() -> _ElectronTables:
    return _ElectronTables()


# -- the spectrum -----------------------------------------------------------------------------------------

def _cells(energies: np.ndarray, above: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``(energy [MeV], particles [1/cm^2])`` of small cells that together
    hold every particle between the first and the last of ``energies``.
    Between two energies the logarithm of the fluence above is linear.
    Where it falls to nothing, it falls as steeply as between the two
    energies before, and the particles left stay in that step."""
    edges = [np.array([])]
    counts = []
    whole = math.log(energies[-1] / energies[0])
    fall = 0.0  # [1/MeV]
    for k in range(len(energies) - 1):
        if above[k] <= 0.0:
            break
        width = energies[k + 1] - energies[k]
        if above[k + 1] > 0.0:
            fall = math.log(above[k] / above[k + 1]) / width
        cells = max(2, math.ceil(_ENERGY_CELLS * math.log(energies[k + 1] / energies[k]) / whole))
        edge = np.geomspace(energies[k], energies[k + 1], cells + 1)
        left = np.exp(-fall * (edge - edge[0]))
        shape = (left - left[-1]) / (1.0 - left[-1]) if fall * width > 1e-9 else 1.0 - (edge - edge[0]) / width
        counts.append((above[k] - above[k + 1]) * -np.diff(shape))
        edges.append(np.sqrt(edge[1:] * edge[:-1]))
    if not counts:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(edges), np.concatenate(counts)


# -- the dose ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class DepthDose:
    """The dose of one kind of particle behind each thickness of :data:`DEPTHS`."""

    particle: str  # "proton" or "electron"
    direct_gy: np.ndarray  # (len(DEPTHS),) [Gy] of the particles themselves
    x_ray_gy: np.ndarray  # (len(DEPTHS),) [Gy] of the electrons' bremsstrahlung; 0 for protons
    fluence_beyond: float  # [1/cm^2] of particles above the spectrum's last energy: not in the dose

    def at(self, thickness_mm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """``(direct, x-ray)`` [Gy] behind each ``thickness_mm`` of aluminium."""
        return _between(self.direct_gy, thickness_mm), _between(self.x_ray_gy, thickness_mm)


def _between(dose: np.ndarray, thickness_mm) -> np.ndarray:
    """``dose`` at ``thickness_mm`` [mm], linear in the logarithms; 0 next to a 0."""
    depth = areal_density(np.atleast_1d(np.asarray(thickness_mm, dtype=float)))
    if np.any(depth < DEPTHS[0]) or np.any(depth > DEPTHS[-1]):
        raise ShieldingDoseError("the shield is thinner or thicker than NIST's tables")
    k = np.clip(np.searchsorted(DEPTHS, depth, side="right") - 1, 0, len(DEPTHS) - 2)
    share = np.log(depth / DEPTHS[k]) / np.log(DEPTHS[k + 1] / DEPTHS[k])
    low, high = dose[k], dose[k + 1]
    both = (low > 0.0) & (high > 0.0)
    logs = np.log(np.where(both, low, 1.0)) * (1.0 - share) + np.log(np.where(both, high, 1.0)) * share
    return np.where(both, np.exp(logs), 0.0)


def areal_density(thickness_mm):
    """[g/cm^2] of ``thickness_mm`` [mm] of aluminium."""
    return thickness_mm * ALUMINIUM_DENSITY / 10.0


def _whole_sphere(dose: np.ndarray) -> np.ndarray:
    """The dose at the centre of a solid sphere, from that at the same depth
    in a thick slab that is hit from one side:
    2 D (1 - d ln D / d ln z) (Seltzer 1980, NBS TN 1116)."""
    some = len(dose) if np.all(dose > 0.0) else int(np.argmin(dose > 0.0))
    out = np.zeros(len(dose))
    if some < 4:
        return out
    slope = _Curve(np.log(DEPTHS[:some]), np.log(dose[:some])).slopes()[:, 0]
    out[:some] = 2.0 * dose[:some] * (1.0 - slope)
    return np.maximum(out, 0.0)


def depth_dose(particle: str, energies_mev, fluence_above, material: str = "silicon",
               geometry: str = "sphere") -> DepthDose:
    """The dose in ``material`` (of :data:`MATERIALS`) behind aluminium, of
    ``particle`` ("proton" or "electron") with the omnidirectional fluence
    ``fluence_above`` (k,) [1/cm^2] above each of ``energies_mev`` (k,)
    [MeV]. ``geometry``: of :data:`GEOMETRIES`."""
    if material not in MATERIALS:
        raise ShieldingDoseError(f"material {material!r} is not one of {', '.join(MATERIALS)}")
    if geometry not in GEOMETRIES:
        raise ShieldingDoseError(f"shield shape {geometry!r} is not one of {', '.join(GEOMETRIES)}")
    energies, above = np.asarray(energies_mev, dtype=float), np.asarray(fluence_above, dtype=float)
    if (len(energies) < 2 or len(energies) != len(above) or energies[0] <= 0.0 or np.any(np.diff(energies) <= 0.0)
            or not np.all(np.isfinite(above)) or np.any(above < 0.0) or np.any(np.diff(above) > 0.0)):
        raise ShieldingDoseError("a spectrum needs rising energies and a fluence above them that does not rise")
    energy, count = _cells(energies, above)
    index = MATERIALS[material].index
    x_ray = np.zeros(len(DEPTHS))
    if not len(energy):
        direct = np.zeros(len(DEPTHS))
    elif particle == "proton":
        direct = count @ _proton_tables().response(energy, index)
    else:
        parts = _electron_tables().response(energy, index, finite=geometry == "slab")
        direct, x_ray = count @ parts[0], count @ parts[1]
    if geometry == "sphere":
        direct, x_ray = _whole_sphere(direct), _whole_sphere(x_ray)
    return DepthDose(particle, direct, x_ray, float(above[-1]))
