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

"""Whether a case of a Monte Carlo batch can run again (plan A3, decision
MC-17), without Basilisk: the window asks before it clears the shown run's
views, on the GUI thread, and ``engine.monte_carlo.case_parameters`` asks
the same before it builds the case.

A case is refused when the folder has no record of the batch's scenario,
when the scenario's SHA-256 is not the one the batch recorded, when the
batch has no such case, or when the case's ``run<N>.json`` is missing or
cannot be read. Each refusal says why and what to do."""

from __future__ import annotations

import json
from pathlib import Path

from .. import output_provenance


def batch_scenario_hash(archive_dir: Path) -> tuple[str, str] | str:
    """(the batch's ``scenario_sha256``, its ``scenario_file`` or "") from
    the folder's ``archive.provenance.json``, or the refusal's text."""
    path = archive_dir / "archive.provenance.json"
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return (f"{archive_dir} has no archive.provenance.json, so the scenario of its batch is not known and a "
                "case cannot be checked against it. Choose the folder of a finished batch.")
    except (OSError, ValueError) as exc:
        return f"could not read {path}: {exc}"
    digest = record.get("scenario_sha256") if isinstance(record, dict) else None
    if not isinstance(digest, str) or not digest:
        return f"{path} does not record the scenario's SHA-256, so a case cannot be checked against the scenario."
    name = record.get("scenario_file")
    return digest, name if isinstance(name, str) else ""


def batch_seed(archive_dir: str | Path) -> int | None:
    """The batch seed (``monte_carlo_seed``) the folder's
    ``archive.provenance.json`` records, or None: a batch without one
    (Basilisk's own seeding), made before it was recorded (2.14.2 and
    earlier), or a record that cannot be read (decision MC-20)."""
    try:
        record = json.loads((Path(archive_dir) / "archive.provenance.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    seed = record.get("monte_carlo_seed") if isinstance(record, dict) else None
    return seed if isinstance(seed, int) and not isinstance(seed, bool) else None


def _record(archive_dir: Path) -> dict:
    """The folder's ``archive.provenance.json``, or {} when it cannot be read."""
    try:
        record = json.loads((Path(archive_dir) / "archive.provenance.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def batch_case_count(archive_dir: str | Path) -> int | None:
    """The batch's number of cases, its added cases included: the
    ``monte_carlo_settings.num_runs`` of its provenance, which
    ``engine.monte_carlo.add_cases`` writes again (decision MC-49); None
    when the folder does not record it. The scenario's own number of runs
    stays what it was, so a case added in the window can run again."""
    settings = _record(Path(archive_dir)).get("monte_carlo_settings")
    runs = settings.get("num_runs") if isinstance(settings, dict) else None
    return runs if isinstance(runs, int) and not isinstance(runs, bool) and runs > 0 else None


#: The batch's external flight software in ``monte_carlo_settings`` (slice SW-24): a list, one entry per
#: spacecraft, with ``spacecraft``, ``binary`` and ``binary_sha256``. Only a batch flown with it has the key.
FLIGHT_SOFTWARE_KEY = "flight_software"
NO_ADDED_FLIGHTS = ("No cases were added: the batch was flown with external flight software in the loop. Run a new "
                    "batch with more runs.")


def batch_flight_software(archive_dir: str | Path) -> list[dict]:
    """The external programs the batch was flown with; [] for a batch
    flown with the simulation's own flight software."""
    settings = _record(Path(archive_dir)).get("monte_carlo_settings")
    flown = settings.get(FLIGHT_SOFTWARE_KEY) if isinstance(settings, dict) else None
    return [entry for entry in flown if isinstance(entry, dict)] if isinstance(flown, list) else []


def needs_flight_software(archive_dir: str | Path, case: int) -> str:
    """Why ``case`` of a batch with external programs cannot run without them."""
    flown = ", ".join(f"{entry.get('binary', '?')} as {entry.get('spacecraft', '?')}"
                      for entry in batch_flight_software(archive_dir))
    return (f"Case {case} was not run: the batch in {archive_dir} was flown with external flight software in the "
            f"loop ({flown}). Give the program again (--sil), or choose it under SIL mode.")


def add_cases_refusal(scenario, archive_dir: str | Path, count: int = 1) -> str:
    """Why ``count`` cases cannot be added to the batch in ``archive_dir``
    with ``scenario`` (the window's Add cases..., backlog item MC-L2,
    decision MC-55), or "" when they can. The light checks of
    ``engine.monte_carlo.add_cases``, without Basilisk, so the window asks
    before it starts anything: the batch's scenario is ``scenario`` as it
    is, the batch is an orbit batch of random draws with its summary, and
    the cases stay within ``MAX_MONTE_CARLO_RUNS``. ``add_cases`` checks
    again, and more (the summary holds cases 0 to N - 1)."""
    from ..schema.scenario import MAX_MONTE_CARLO_RUNS
    from . import monte_carlo_results

    archive_dir = Path(archive_dir)
    found = batch_scenario_hash(archive_dir)
    if isinstance(found, str):
        return found.replace("a case cannot be checked", "cases cannot be added")
    batch_digest, batch_file = found
    digest = output_provenance.scenario_sha256(scenario)
    if digest != batch_digest:
        named = f" ({batch_file})" if batch_file else ""
        return (f"No cases were added: the scenario changed since the batch in {archive_dir} (scenario SHA-256 "
                f"{digest} now, {batch_digest} at the batch). Cases drawn from another scenario are not the same "
                f"batch. Open the batch's own scenario{named} as it was when the batch ran, then add the cases.")
    if batch_flight_software(archive_dir):
        return NO_ADDED_FLIGHTS
    settings = _record(archive_dir).get("monte_carlo_settings") or {}
    if settings.get("sampling", "random") != "random":
        return ("No cases were added: the batch has a Latin hypercube design of its own number of runs, and a case "
                "added would fall outside its strata. Run a new batch with more runs.")
    try:
        batch = monte_carlo_results.load(archive_dir)
    except monte_carlo_results.MonteCarloResultsError as exc:
        return f"No cases were added: cases can be added only to a batch with its summary ({exc})."
    if batch.kind != "orbit":
        return f"No cases were added: this is a {batch.kind} batch, and cases can be added only to an orbit batch."
    first = batch_case_count(archive_dir)
    if first is None:
        return f"No cases were added: {archive_dir} does not record the batch's number of cases."
    if first + count > MAX_MONTE_CARLO_RUNS:
        return (f"No cases were added: the batch would have {first + count} cases, and at most "
                f"{MAX_MONTE_CARLO_RUNS} are allowed.")
    return ""


def read_case(scenario, archive_dir: str | Path, case: int) -> tuple[dict, str] | str:
    """(the entries of ``run<case>.json``, the batch's scenario SHA-256) when
    ``case`` of the batch in ``archive_dir`` can run again with
    ``scenario``, else the refusal's text (module docstring)."""
    archive_dir = Path(archive_dir)
    found = batch_scenario_hash(archive_dir)
    if isinstance(found, str):
        return found
    batch_digest, batch_file = found
    digest = output_provenance.scenario_sha256(scenario)
    if digest != batch_digest:
        named = f" ({batch_file})" if batch_file else ""
        return (f"Case {case} was not run: the scenario changed since the batch in {archive_dir} (scenario SHA-256 "
                f"{digest} now, {batch_digest} at the batch). With a changed scenario the same case would be a "
                f"different case. Open the batch's own scenario{named} as it was when the batch ran, then run the "
                "case again.")
    runs = batch_case_count(archive_dir) or scenario.monte_carlo.num_runs  # with the cases added (MC-55)
    if isinstance(case, bool) or not isinstance(case, int) or not 0 <= case < runs:
        return f"the batch has no case {case}: its cases are 0 to {runs - 1}"
    path = archive_dir / f"run{case}.json"
    try:
        params = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return (f"{archive_dir} has no run{case}.json: case {case} did not start in this batch (a cancelled batch "
                "keeps only the cases it started)")
    except (OSError, ValueError) as exc:
        return f"could not read {path}: {exc}"
    if not isinstance(params, dict):
        return f"{path} is not the parameter file of a case"
    return params, batch_digest


def case_refusal(scenario, archive_dir: str | Path, case: int) -> str:
    """Why ``case`` of the batch in ``archive_dir`` cannot run again with
    ``scenario``, or "" when it can."""
    found = read_case(scenario, archive_dir, case)
    return found if isinstance(found, str) else ""
