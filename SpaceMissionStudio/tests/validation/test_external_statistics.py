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
"""The statistics of a Monte Carlo batch and its draws against R."""

import random

import numpy as np
import pytest
from external_cases import NOISE, STATISTICS
from external_check import agrees, below, normal, reference, scenario, worst

from spacemissionstudio.engine import monte_carlo, monte_carlo_requirements, monte_carlo_results
from spacemissionstudio.engine import monte_carlo_statistics as statistics
from spacemissionstudio.schema.scenario import DispersionConfig


def test_the_statistics_of_a_batch_match_r():
    """STA-01."""
    case, title = STATISTICS, "STA-01 statistics of a batch"
    theirs = reference("r_statistics")["results"]
    first, second = np.array(case["first"]), np.array(case["second"])
    agrees(title, "percentiles",
           worst(statistics.outcome_statistics(statistics.Column("first [m]", first), case["percents"]).values,
                 theirs["percentiles"]), 1e-9, "-")
    agrees(title, "sample and population standard deviation",
           worst([float(monte_carlo_results.spread(first, name)) for name in ("sample", "population")], theirs["spread"]),
           1e-9, "-")
    agrees(title, "Pearson's and Spearman's correlation",
           worst([statistics.correlation(first, second, name)[0] for name in ("pearson", "spearman")],
                 theirs["correlation"]), 1e-9, "-")
    agrees(title, "upper Clopper-Pearson bound of a probability",
           worst([monte_carlo_requirements.clopper_pearson_upper(k, n, confidence)
                  for k, n in case["counts"] for confidence in case["confidences"]], theirs["bounds"]), 1e-9, "-")
    agrees(title, "runs needed to show a probability",
           worst([statistics.runs_to_show(p, confidence, k) for p, confidence, k in case["shows"]], theirs["runs"]),
           0, "runs")


@pytest.mark.parametrize("quantity", ["dry_mass_kg", "drag_coeff", "srp_coeff", "angular_rate_bn_b", "center_of_mass_b_m"])
def test_the_draws_of_a_batch_have_the_distribution_that_was_set(quantity):
    """STA-02: normal and uniform draws, by R's limits for so many samples."""
    made = scenario()
    made.spacecraft[0].hub_mass_kg = 100.0
    title, several = f"STA-02 draws of {quantity}", quantity in ("angular_rate_bn_b", "center_of_mass_b_m")
    center = 0.0 if several else 2.0
    unit = np.degrees(1.0) if quantity == "angular_rate_bn_b" else 1.0  # set in deg/s, drawn in rad/s

    def draws(kind: str, **settings) -> np.ndarray:
        random.seed(20260301)
        np.random.seed(20260301)  # noqa: NPY002 -- the generators that Basilisk draws from
        built = monte_carlo._build_dispersion(
            DispersionConfig(spacecraft=made.spacecraft[0].name, quantity=quantity, kind=kind, **settings), made)
        values = np.array([np.ravel(built.generate(None)) for _ in range(NOISE["samples"])], dtype=float) * unit
        assert values.shape == (NOISE["samples"], 3 if several else 1)
        return values

    normal(f"{title} (normal)", draws("normal", std_deviation=0.05, **({} if several else {"mean": center})) - center, 0.05)
    low, high = (-0.1, 0.3) if several else (1.5, 2.5)
    for column in draws("uniform", bounds=[low, high]).T:
        assert low <= column.min() and column.max() <= high
        below(f"{title} (uniform)", column, [low + k * (high - low) for k in NOISE["levels"]])


def test_a_latin_hypercube_has_one_run_in_each_part_of_each_setting():
    """STA-03: the property that defines the design (McKay, Beckman and Conover, 1979)."""
    runs = 50
    design = monte_carlo.latin_hypercube(runs, 4, seed=3)
    parts = np.sort(np.floor(design * runs), axis=0)
    agrees("STA-03 Latin hypercube", "parts of the range without exactly one run",
           np.abs(parts - np.arange(runs)[:, None]).max(), 0, "parts")
