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
"""References from R (GPL-2 or GPL-3; only its results are in the repository):
the limits of statistical tests. ``Rscript`` must be on the path, or in the
environment variable ``RSCRIPT``.

    python r_refs.py [--only noise pointing statistics walk]"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

RSCRIPT, MADE_WITH = os.environ.get("RSCRIPT", "Rscript"), "r_refs.py"


def run(code: str) -> list[list[float]]:
    """The numbers that an R program prints, line by line."""
    done = subprocess.run([RSCRIPT, "--vanilla", "-e", "options(digits=15, scipen=-5, width=10000)\n" + code],
                          capture_output=True, text=True, check=True)
    return [[float(x) for x in line.split()] for line in done.stdout.splitlines() if line.strip()]


def program() -> str:
    done = subprocess.run([RSCRIPT, "--vanilla", "-e", "cat(R.version$major, R.version$minor, sep='.')"],
                          capture_output=True, text=True, check=True)
    return f"R {done.stdout.strip()}"


def noise() -> None:
    """SEN-01: limits of the spread and of the shares below the deciles of a normal noise."""
    n, chance, levels = cases.NOISE["samples"], cases.NOISE["chance"], ", ".join(map(str, cases.NOISE["levels"]))
    spread, mean, quantiles, low, high = run(f"""
        n <- {n}; a <- {chance}; p <- c({levels})
        cat(sqrt(qchisq(c(a/2, 1-a/2), n-1)/(n-1)), "\\n"); cat(qt(1-a/2, n-1)/sqrt(n), "\\n")
        cat(qnorm(p), "\\n"); cat(qbinom(a/2, n, p), "\\n"); cat(qbinom(1-a/2, n, p), "\\n")""")
    reference_file.write("r_noise", program(), MADE_WITH, cases.NOISE,
                         {"spread": spread, "mean": mean, "quantiles": quantiles, "fewest": low, "most": high},
                         "limits of the sample's spread and mean (in units of the noise), the normal distribution's deciles, "
                         "and limits of the number of samples below each")


def walk() -> None:
    """SEN-07: the length of two and of three independent errors that walk within their bound, in units of the bound."""
    case = cases.WALK
    three, two = run(f"""
        set.seed(1); n <- {case["chains"]}; b <- {case["bound_over_step"]}; x <- matrix(0, n, 3)
        for (k in 1:{case["steps"]}) x <- pmax(pmin(x + matrix(rnorm(3*n), n, 3), b), -b)
        p <- c({", ".join(map(str, case["levels"]))})
        cat(quantile(sqrt(rowSums(x^2))/b, p), "\\n"); cat(quantile(sqrt(rowSums(x[,1:2]^2))/b, p), "\\n")""")
    reference_file.write("r_walk", program(), MADE_WITH, case, {"three": three, "two": two},
                         "the deciles of the length of three and of two errors over the bound")


def statistics() -> None:
    """STA-01: what a Monte Carlo batch is summed up by."""
    case = cases.STATISTICS

    def listed(values) -> str:
        return f"c({', '.join(map(repr, values))})"

    limits = "\n".join(f'cat({k}, {n}, {c}, if ({k} < {n}) qbeta({c}, {k} + 1, {n} - {k}) else 1, "\\n")'
                       for k, n in case["counts"] for c in case["confidences"])
    fewest = "\n".join(f"n <- {k} + 1; while (qbeta({c}, {k} + 1, n - {k}) > {p}) n <- n + 1; cat(n, '\\n')"
                       for p, c, k in case["shows"])
    found = run(f"""
        a <- {listed(case["first"])}; b <- {listed(case["second"])}
        cat(quantile(a, {listed(case["percents"])}/100, type=7), "\\n")
        cat(sd(a), sd(a)*sqrt((length(a)-1)/length(a)), "\\n")
        cat(cor(a, b), cor(a, b, method="spearman"), "\\n")
        {limits}
        {fewest}""")
    count = len(case["counts"]) * len(case["confidences"])
    reference_file.write("r_statistics", program(), MADE_WITH, case,
                         {"percentiles": found[0], "spread": found[1], "correlation": found[2],
                          "bounds": [row[3] for row in found[3:3 + count]], "runs": [int(r[0]) for r in found[3 + count:]]},
                         "percentiles; sample and population standard deviation; Pearson's and Spearman's correlation; upper "
                         "Clopper-Pearson bound for each count and confidence; fewest runs that show a probability")


def pointing() -> None:
    """PNT-01: the factors of a pointing budget."""
    case = cases.POINTING
    levels, lengths = (", ".join(map(str, case[k])) for k in ("probabilities", "windows"))
    one, cone, share = run(f"""
        p <- c({levels}); cat(qnorm((1 + p)/2), "\\n"); cat(sqrt(qchisq(p, 2)), "\\n")
        # the largest distance of a sinusoid from its mean in a window, over the window's phase
        far <- function(r) {{ w <- 2*pi*r; x <- seq(0, 1, length.out=2001)*w
          away <- function(s) {{ m <- integrate(sin, s, s + w, rel.tol=1e-11)$value/w; max(abs(sin(s + x) - m)) }}
          starts <- seq(0, 2*pi, length.out=721); max(sapply(starts, away)) }}
        cat(sapply(c({lengths}), far), "\\n")""")
    reference_file.write("r_pointing", program(), MADE_WITH, case, {"one_axis": one, "cone": cone, "relative": share},
                         "the normal and the circular factor of each probability; a sinusoid's largest distance from the "
                         "mean of a window")


JOBS = {"noise": noise, "pointing": pointing, "statistics": statistics, "walk": walk}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
