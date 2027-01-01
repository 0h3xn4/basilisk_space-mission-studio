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

    python r_refs.py [--only noise]"""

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


JOBS = {"noise": noise}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
