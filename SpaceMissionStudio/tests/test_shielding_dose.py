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
"""The dose behind aluminium (engine.shielding_dose): against NIST's own
SHIELDOSE-2 program, against physics that needs no program, and its
refusals."""

import numpy as np
import pytest

from spacemissionstudio.engine import shielding_dose as sd

PROTON_MEV = np.geomspace(0.1, 400.0, 301)
ELECTRON_MEV = np.geomspace(0.04, 7.0, 301)
#: The fluence above each energy of the spectra 1e4 E^-1.5 (protons) and 1e6 exp(-E / 0.8) (electrons) [1/(cm^2 MeV)].
PROTONS_ABOVE = 2e4 * (PROTON_MEV ** -0.5 - 400.0 ** -0.5)
ELECTRONS_ABOVE = 0.8e6 * (np.exp(-ELECTRON_MEV / 0.8) - np.exp(-7.0 / 0.8))
RAD = 0.01  # [Gy]

#: What NIST's SHIELDOSE-2, version 2.10, gives for these two spectra: the Fortran of the IRBEM library in SpacePy
#: 0.8.0, compiled with gfortran 13 (71 depths from 0.001 to 50 g/cm^2, 1001 energies, no nuclear reactions). Per row the
#: depth [g/cm^2], then the dose [rad] of the protons, of the electrons and of the bremsstrahlung, each in a thick slab,
#: behind a slab, and half of that at the centre of a sphere.
NIST = {
    "silicon": (
        (0.047665, 0.0015842, 0.0015842, 0.0027391, 0.0079189, 0.0052037, 0.010979, 2.2461e-05, 1.1986e-05, 2.8265e-05),
        (0.16415, 0.00064339, 0.00064339, 0.0011144, 0.0039552, 0.0026184, 0.0071253, 1.4024e-05, 8.4838e-06, 2.1409e-05),
        (0.48431, 0.00029173, 0.00029173, 0.00050515, 0.0010889, 0.00072646, 0.0029627, 6.4396e-06, 4.5459e-06, 1.2286e-05),
        (1.429, 0.00013172, 0.00013172, 0.00023019, 5.7358e-05, 3.866e-05, 0.00029382, 2.3275e-06, 1.8568e-06, 4.3435e-06),
        (3.6124, 6.5155e-05, 6.5155e-05, 0.00011528, 4.0196e-08, 2.6383e-08, 8.3488e-07, 1.1928e-06, 9.5086e-07, 1.928e-06),
        (9.1319, 3.0531e-05, 3.0531e-05, 5.7302e-05, 0, 0, 0, 6.16e-07, 4.8572e-07, 1.16e-06),
        (23.085, 1.2137e-05, 1.2137e-05, 2.6474e-05, 0, 0, 0, 1.8417e-07, 1.4663e-07, 5.4421e-07),
    ),
    "water": (
        (0.047665, 0.0021794, 0.0021794, 0.0038227, 0.010305, 0.0067467, 0.014302, 3.3373e-05, 1.6428e-05, 4.4854e-05),
        (0.16415, 0.00086045, 0.00086045, 0.0015089, 0.0051413, 0.0033897, 0.0092638, 1.682e-05, 8.6891e-06, 2.8887e-05),
        (0.48431, 0.0003821, 0.0003821, 0.0006682, 0.0014132, 0.00093865, 0.0038493, 5.8607e-06, 3.5527e-06, 1.3078e-05),
        (1.429, 0.00016972, 0.00016972, 0.00029883, 7.4041e-05, 4.9696e-05, 0.00037967, 1.6787e-06, 1.3194e-06, 3.2716e-06),
        (3.6124, 8.3028e-05, 8.3028e-05, 0.00014768, 5.1923e-08, 3.4155e-08, 1.07e-06, 9.0918e-07, 7.6634e-07, 1.3691e-06),
        (9.1319, 3.86e-05, 3.86e-05, 7.2708e-05, 0, 0, 0, 5.0201e-07, 4.2429e-07, 9.1491e-07),
        (23.085, 1.5284e-05, 1.5284e-05, 3.3379e-05, 0, 0, 0, 1.5706e-07, 1.3412e-07, 4.5506e-07),
    ),
}
SHAPES = (("medium", 1.0), ("slab", 1.0), ("sphere", 2.0))  # and how many times NIST's number the dose is


@pytest.mark.parametrize("material", NIST)
@pytest.mark.parametrize("column", range(3))
def test_the_dose_is_that_of_nists_program(material, column):
    """Every depth, particle and shape: within 0.25 % in a slab and 1 % at the
    centre of a sphere. Finer steps on our side do not change the difference:
    it is NIST's own steps. The X-rays in a sphere, straight lines between
    NIST's depths, are within 3 %. Where the last electrons stop, at a dose 10,000
    times below that of a thin shield, 10 %."""
    shape, times = SHAPES[column]
    table = np.array(NIST[material])
    thickness = table[:, 0] * 10.0 / sd.ALUMINIUM_DENSITY  # [mm]
    protons = sd.depth_dose("proton", PROTON_MEV, PROTONS_ABOVE, material, shape).at(thickness)
    electrons = sd.depth_dose("electron", ELECTRON_MEV, ELECTRONS_ABOVE, material, shape).at(thickness)
    tolerance = 1e-2 if shape == "sphere" else 2.5e-3
    assert np.all(protons[1] == 0.0)
    for first, ours in ((1, protons[0]), (4, electrons[0]), (7, electrons[1])):
        nist = times * RAD * table[:, first + column]
        most = nist > 1e-4 * nist[0]
        rel = 3.0 * tolerance if first == 7 and shape == "sphere" else tolerance
        assert most.sum() >= 4 and ours[most] == pytest.approx(nist[most], rel=rel), first
        assert ours == pytest.approx(nist, rel=0.1), first


def test_the_ranges_are_those_nasa_prints_of_the_tables():
    """NASA/TM-20230010640, tables 7.1-1 and 7.1-2, print ranges of
    SHIELDOSE-2's own data [g/cm^2]: a copy of the tables made apart from ours."""
    protons = {0.01: 5.94e-5, 0.1: 2.63e-4, 1.0: 3.95e-3, 7.0: 9.21e-2, 100.0: 1.00e1}  # 9.98 there, 10.01 in the data
    electrons = {0.005: 1.092e-4, 0.01: 3.539e-4, 0.1: 1.872e-2, 1.0: 5.546e-1, 7.0: 4.243}
    for tables, printed in ((sd._proton_tables(), protons), (sd._electron_tables(), electrons)):
        ranges = np.exp(tables.range(np.log(list(printed)))[:, 0])
        assert ranges == pytest.approx(list(printed.values()), rel=3e-3)


def test_a_thin_shield_gives_the_fluence_times_the_stopping_power():
    """Protons of 100 MeV through 0.1 mm of aluminium lose next to nothing:
    the dose in aluminium is the fluence times the stopping power, which is
    the inverse slope of NIST's range table. From one side it is half."""
    energies, above = np.array([99.0, 101.0]), np.array([1e9, 0.0])
    lower, upper = np.exp(sd._proton_tables().range(np.log([95.0, 105.0]))[:, 0])
    expected = 1e9 * (10.0 / (upper - lower)) * 1.602176634e-10  # [Gy]
    whole = sd.depth_dose("proton", energies, above, "aluminium", "sphere").at(0.1)[0][0]
    side = sd.depth_dose("proton", energies, above, "aluminium", "slab").at(0.1)[0][0]
    assert whole == pytest.approx(expected, rel=0.01) and side == pytest.approx(0.5 * whole, rel=0.01)


def test_a_thick_slab_takes_up_all_the_energy_that_enters():
    """An isotropic fluence sends a quarter of itself through a plane. The
    protons that enter stop inside: the dose over all depths adds up to
    their energy. Of electrons a part is scattered back."""
    for particle, energy, low, high in (("proton", 20.0, 0.98, 1.01), ("electron", 1.0, 0.75, 0.95)):
        found = sd.depth_dose(particle, [0.99 * energy, 1.01 * energy], [1e9, 0.0], "aluminium", "medium")
        entered = 0.25 * 1e9 * energy * 1.602176634e-10  # [Gy g/cm^2]
        taken = np.trapezoid(found.direct_gy, sd.DEPTHS) + found.direct_gy[0] * sd.DEPTHS[0]
        assert low < taken / entered < high, particle


def test_the_known_error_of_nists_file_is_corrected():
    """NIST's file has the bremsstrahlung of the thick and of the finite slab
    in each other's place for every material but aluminium (NASA/TM-20230010640,
    7.1.4). Right way round, a thin slab makes hardly any X-rays, in every
    material as in aluminium."""
    tables = sd._electron_tables()
    thin = tables.x_ray_ratios[..., 0]  # (energies, materials, thick or finite) at the least depth
    assert np.all(thin[4:, :, 1] < 0.15 * thin[4:, :, 0])


def test_every_particle_of_the_spectrum_is_counted_once():
    """The cells of a spectrum hold what lies between its first and its last
    energy, also where it is flat, or falls to nothing; what is beyond is told apart."""
    energies = np.array([1.0, 2.0, 4.0, 8.0, 16.0])
    for above in ([9e5, 5e4, 7e3, 100.0, 40.0], [500.0, 500.0, 20.0, 0.0, 0.0], [7.0, 0.0, 0.0, 0.0, 0.0]):
        energy, count = sd._cells(energies, np.array(above))
        assert np.all(count >= 0.0) and count.sum() == pytest.approx(above[0] - above[-1])
        for k, edge in enumerate(energies[:-1]):
            assert count[energy > edge].sum() == pytest.approx(above[k] - above[-1], abs=1e-6)
    assert sd.depth_dose("proton", energies, [9.0, 8.0, 7.0, 6.0, 5.0]).fluence_beyond == 5.0
    nothing = sd.depth_dose("electron", energies, np.zeros(5))
    assert not nothing.direct_gy.any() and not nothing.x_ray_gy.any()


@pytest.mark.parametrize("material", sd.MATERIALS)
def test_the_dose_falls_with_the_shield_and_the_sphere_has_the_most(material):
    """Each of NIST's materials, for the electrons with their X-rays."""
    thickness = np.array([0.1, 0.5, 2.0, 5.0, 20.0])
    doses = {}
    for shape in sd.GEOMETRIES:
        direct, x_ray = sd.depth_dose("electron", ELECTRON_MEV, ELECTRONS_ABOVE, material, shape).at(thickness)
        doses[shape] = direct + x_ray
        assert np.all(np.diff(doses[shape]) < 0.0)
    assert np.all(doses["sphere"] > doses["medium"]) and np.all(doses["medium"] > doses["slab"])


def test_what_the_tables_cannot_answer_is_an_error():
    """A material, a shape, a spectrum and a thickness that are not there."""
    with pytest.raises(sd.ShieldingDoseError, match="material"):
        sd.depth_dose("proton", [1.0, 2.0], [2.0, 1.0], material="lead")
    with pytest.raises(sd.ShieldingDoseError, match="shield shape"):
        sd.depth_dose("proton", [1.0, 2.0], [2.0, 1.0], geometry="cube")
    for energies, above in (([1.0, 2.0], [1.0, 2.0]), ([2.0, 1.0], [2.0, 1.0]), ([1.0], [1.0]), ([1.0, 2.0], [np.nan, 1.0]),
                            ([0.0, 1.0], [2.0, 1.0]), ([1.0, 2.0], [1.0, -1.0])):
        with pytest.raises(sd.ShieldingDoseError, match="spectrum"):
            sd.depth_dose("proton", energies, above)
    found = sd.depth_dose("proton", [1.0, 2.0], [2.0, 1.0])
    for thickness in (0.001, 500.0):
        with pytest.raises(sd.ShieldingDoseError, match="thinner or thicker"):
            found.at(thickness)


def test_a_damaged_table_is_an_error_with_its_name(tmp_path, monkeypatch):
    """A table that is missing or cut short does not give a wrong dose."""
    cut = tmp_path / "protbas2.txt"
    monkeypatch.setitem(sd.TABLE_FILES, "proton", cut)
    with pytest.raises(sd.ShieldingDoseError, match="protbas2.txt"):
        sd._ProtonTables()
    text = (sd.DATA_DIR / "protbas2.txt").read_text(encoding="ascii")
    cut.write_text(text[:len(text) // 2], encoding="ascii")
    with pytest.raises(sd.ShieldingDoseError, match="cut short"):
        sd._ProtonTables()
