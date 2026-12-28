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
"""The Prince-Dormand 8(7) integrator (``sim_settings.integrator = "dp87"``)
for long orbit-only runs.

**What it is.** The embedded Runge-Kutta pair RK8(7)13M of Prince and
Dormand: 13 stages, an 8th-order solution that is propagated and a
7th-order one that only estimates the error (P. J. Prince, J. R. Dormand,
"High order embedded Runge-Kutta formulae", J. Comput. Appl. Math. 7(1),
1981, pp. 67-75, Table 2). The coefficients below are the paper's rational
approximations; GMAT's ``PrinceDormand78`` propagator uses the same ones
(``GMAT_forked/src/base/propagator/PrinceDormand78.cpp``, checked number by
number; no GMAT code is used). :func:`order_conditions` checks them.

**How it runs.** Basilisk 2.13 has a generic embedded Runge-Kutta class
(``svIntegrators.svIntegratorAdaptiveRungeKutta``, here with 13 stages:
``svIntegratorAdaptiveRungeKutta13``). It integrates each dynamics step in
substeps whose length its error control picks, and propagates the
higher-order solution. So no Basilisk code changes (CLAUDE.md hard rule):
this module only gives Basilisk the table.

**Why it exists.** RKF78 is also an 8(7) pair, but its error estimate
belongs to the 7th-order solution, so at the same tolerance it takes the
same steps and is less accurate. Measured 2026-12-19 over ten days of
two-body flight against Kepler's solution, relative tolerance 1e-12:
7000 km circular, 600 s dynamics step, RKF78 20 m off, Prince-Dormand
0.40 m, in the same time; e = 0.3, 600 s, 17 m against 0.03 m. A long
dynamics step therefore keeps the orbit, and a long run takes far fewer
steps (decision LRI-1).
"""

from __future__ import annotations

from fractions import Fraction

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.simulation import svIntegrators

NAME = "dp87"
TITLE = "Prince-Dormand 8(7)"
ORDER = 8  # the order of the propagated solution, Basilisk's largest_order
STAGES = 13

_F = Fraction

# c: the stage times as fractions of the step.
C = (_F(0), _F(1, 18), _F(1, 12), _F(1, 8), _F(5, 16), _F(3, 8), _F(59, 400), _F(93, 200),
     _F(5490023248, 9719169821), _F(13, 20), _F(1201146811, 1299019798), _F(1), _F(1))

# A: the stage weights, row i holding the weights of stages 0 .. i-1 (only the non-zero ones listed).
_A_ROWS: tuple[dict[int, _F], ...] = (
    {},
    {0: _F(1, 18)},
    {0: _F(1, 48), 1: _F(1, 16)},
    {0: _F(1, 32), 2: _F(3, 32)},
    {0: _F(5, 16), 2: _F(-75, 64), 3: _F(75, 64)},
    {0: _F(3, 80), 3: _F(3, 16), 4: _F(3, 20)},
    {0: _F(29443841, 614563906), 3: _F(77736538, 692538347), 4: _F(-28693883, 1125000000),
     5: _F(23124283, 1800000000)},
    {0: _F(16016141, 946692911), 3: _F(61564180, 158732637), 4: _F(22789713, 633445777),
     5: _F(545815736, 2771057229), 6: _F(-180193667, 1043307555)},
    {0: _F(39632708, 573591083), 3: _F(-433636366, 683701615), 4: _F(-421739975, 2616292301),
     5: _F(100302831, 723423059), 6: _F(790204164, 839813087), 7: _F(800635310, 3783071287)},
    {0: _F(246121993, 1340847787), 3: _F(-37695042795, 15268766246), 4: _F(-309121744, 1061227803),
     5: _F(-12992083, 490766935), 6: _F(6005943493, 2108947869), 7: _F(393006217, 1396673457),
     8: _F(123872331, 1001029789)},
    {0: _F(-1028468189, 846180014), 3: _F(8478235783, 508512852), 4: _F(1311729495, 1432422823),
     5: _F(-10304129995, 1701304382), 6: _F(-48777925059, 3047939560), 7: _F(15336726248, 1032824649),
     8: _F(-45442868181, 3398467696), 9: _F(3065993473, 597172653)},
    {0: _F(185892177, 718116043), 3: _F(-3185094517, 667107341), 4: _F(-477755414, 1098053517),
     5: _F(-703635378, 230739211), 6: _F(5731566787, 1027545527), 7: _F(5232866602, 850066563),
     8: _F(-4093664535, 808688257), 9: _F(3962137247, 1805957418), 10: _F(65686358, 487910083)},
    {0: _F(403863854, 491063109), 3: _F(-5068492393, 434740067), 4: _F(-411421997, 543043805),
     5: _F(652783627, 914296604), 6: _F(11173962825, 925320556), 7: _F(-13158990841, 6184727034),
     8: _F(3936647629, 1978049680), 9: _F(-160528059, 685178525), 10: _F(248638103, 1413531060)},
)
A = tuple(tuple(row.get(j, _F(0)) for j in range(STAGES)) for row in _A_ROWS)

# b8: the weights of the 8th-order solution (propagated); b7: of the 7th-order one (error estimate only).
B8 = (_F(14005451, 335480064), _F(0), _F(0), _F(0), _F(0), _F(-59238493, 1068277825), _F(181606767, 758867731),
      _F(561292985, 797845732), _F(-1041891430, 1371343529), _F(760417239, 1151165299),
      _F(118820643, 751138087), _F(-528747749, 2220607170), _F(1, 4))
B7 = (_F(13451932, 455176623), _F(0), _F(0), _F(0), _F(0), _F(-808719846, 976000145),
      _F(1757004468, 5645159321), _F(656045339, 265891186), _F(-3867574721, 1518517206),
      _F(465885868, 322736535), _F(53011238, 667516719), _F(2, 45), _F(0))


def order_conditions() -> dict:
    """The table's consistency, exactly (rational arithmetic): the largest
    deviation of a row sum of ``A`` from its ``c`` (the rational
    approximations leave about 1e-17), and for each weight set the
    highest ``k`` up to which ``sum(b c^(m-1)) = 1/m`` holds for every
    ``m <= k`` within 1e-15 (the quadrature conditions: at least 8 for ``b8``, 7 for
    ``b7``)."""
    row_error = max(abs(float(sum(A[i]) - C[i])) for i in range(STAGES))

    def quadrature_order(weights) -> int:
        order = 0
        for m in range(1, 12):
            if abs(float(sum(b * C[i] ** (m - 1) for i, b in enumerate(weights)) - _F(1, m))) > 1e-15:
                break
            order = m
        return order

    return {"row_sum_error": row_error, "b8_quadrature_order": quadrature_order(B8),
            "b7_quadrature_order": quadrature_order(B7)}


def _floats(values) -> list[float]:
    return [float(value) for value in values]


def prince_dormand_87(dynamic_object):
    """A Basilisk ``svIntegratorAdaptiveRungeKutta13`` with the Prince-Dormand
    8(7) table for ``dynamic_object`` (a ``spacecraft.Spacecraft``).
    Basilisk's ``b`` weights are the lower-order (error-estimate) ones and
    ``b_star`` the propagated higher-order ones (``svIntegratorAdaptiveRungeKutta.h``:
    the integrator keeps the state built from ``bStarArray``); swapped, the
    ten-day two-body test above was 21 m off instead of 0.40 m."""
    return svIntegrators.svIntegratorAdaptiveRungeKutta(
        dynamic_object, float(ORDER), [_floats(row) for row in A], _floats(B7), _floats(B8), _floats(C))


# The name the build journal records for the integrator (engine.build_journal).
JOURNAL_NAME = "svIntegratorAdaptiveRungeKutta13 (Prince-Dormand 8(7))"
