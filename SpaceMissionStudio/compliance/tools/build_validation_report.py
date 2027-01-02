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
"""Makes the pages of the external validation, ``docs/validation.md`` and
``docs/reference/validation-details.md``, from the measured differences.

    python compliance/tools/build_validation_report.py                  # the pages, from the stored results
    python compliance/tools/build_validation_report.py results.jsonl    # the results of a run first, then the pages

``results.jsonl`` comes from the tests (compliance/validation/external/README.md).
The stored results are ``compliance/validation/external/results.json``."""

from __future__ import annotations

import collections
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXTERNAL = ROOT / "compliance" / "validation" / "external"
RESULTS = EXTERNAL / "results.json"
PAGE = ROOT / "docs" / "validation.md"
DETAILS = ROOT / "docs" / "reference" / "validation-details.md"
sys.path.insert(0, str(EXTERNAL))

import catalogue  # noqa: E402
import registry  # noqa: E402

CASE = re.compile(r"^[A-Z]+-\d+")
SIGNIFICANT = 3  # [-] digits kept of a measured difference
GENERATED = ("<!-- Made by compliance/tools/build_validation_report.py. Change compliance/validation/external/catalogue.py, "
             "registry.py or the tool. -->")
ANSWERS = {
    "program": "Used in a comparison with an outside program, with a value of its own",
    "published": "Used in a comparison with published values, with a value of its own",
    "standard": "Took part in such a comparison with its first value",
    "record": "Changes no result: a name, a note, a colour, a section",
    "run": "Says how a run is carried out, not what it computes",
    "own": "Only the project's own tests check it. No outside comparison",
}


def settings_of_the_scenario() -> dict[str, list[str]]:
    """{class: its settings}, from the list of the scenario's fields."""
    text = (ROOT / "compliance" / "docs" / "ICD_scenario_fields.md").read_text(encoding="utf-8")
    return {part.split("\n")[0]: re.findall(r"^\| `([^`]+)` \|", part, re.MULTILINE) for part in text.split("\n## ")[1:]}


def store(source: Path) -> None:
    """Keep the results of a run of the tests in :data:`RESULTS`."""
    lines = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    programs, rows = collections.defaultdict(set), {}
    used = {"program": collections.defaultdict(set), "published": collections.defaultdict(set)}
    for line in lines:
        test = line["test"]
        if "program" in line:
            programs[test].add(line["program"])
        elif "settings" in line:
            file = test.split("::")[0]
            kind = "program" if file.startswith("tests/validation/") else "published" if file in registry.PUBLISHED_TESTS else None
            about = registry.about(test) if kind else set()
            for name, fields in line["settings"].items() if kind else ():
                if about is None or name in about:
                    used[kind][name] |= set(fields)
    for line in lines:
        if "case" in line:
            key = (line["case"], line["quantity"])
            old = rows.get(key)
            if old is None or _share(line) > _share(old):
                rows[key] = {"programs": old["programs"] if old else set(), **line}
            rows[key]["programs"] |= _named(line, {tool for p in programs[line["test"]] for tool in _tools(p)})
    measured = [{"case": r["case"], "quantity": r["quantity"], "difference": float(f"{r['difference']:.{SIGNIFICANT}g}"),
                 "tolerance": float(f"{r['tolerance']:.{SIGNIFICANT}g}"), "unit": r["unit"], "programs": sorted(r["programs"]),
                 "test": r["test"].split("[")[0]} for _key, r in sorted(rows.items())]
    from importlib.metadata import version

    record = {"made_on": date.today().isoformat(), "basilisk": version("bsk"), "measured": measured,
              "settings": {kind: {name: sorted(fields) for name, fields in sorted(found.items())} for kind, found in used.items()}}
    parts = [f' "made_on": {json.dumps(record["made_on"])}', f' "basilisk": {json.dumps(record["basilisk"])}',
             ' "measured": [\n' + ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in measured) + "\n ]",
             ' "settings": {\n' + ",\n".join(f"  {json.dumps(kind)}: {{\n" + ",\n".join(
                 f"   {json.dumps(name)}: {json.dumps(fields)}" for name, fields in found.items()) + "\n  }"
                 for kind, found in record["settings"].items()) + "\n }"]
    RESULTS.write_text("{\n" + ",\n".join(parts) + "\n}\n", encoding="utf-8", newline="\n")


def _tools(program: str) -> list[str]:
    """The short names of the programs that a reference file names."""
    found = [name for name in catalogue.TOOLS if re.search(rf"(?<![\w-]){re.escape(name)}\b", program)]
    if not found:
        raise ValueError(f"compliance/validation/external/catalogue.py: TOOLS has no line for {program!r}")
    return found


def _named(row: dict, programs: set[str]) -> set[str]:
    """The programs of a test that a difference is measured against: those that it names, else all of them."""
    return {p for p in programs if re.search(rf"(?<![\w-]){re.escape(p)}\b", f"{row['case']} {row['quantity']}")} or programs


def _share(row: dict) -> float:
    """A difference as a part of what is allowed; 0 for a count that must be 0."""
    return row["difference"] / row["tolerance"] if row["tolerance"] else row["difference"]


def _number(value: float) -> str:
    """Three digits at most, without an exponent where that is readable."""
    if value == 0:
        return "0"
    if 1e-4 <= abs(value) < 1e5:
        text = f"{value:.3g}"
        return f"{float(text):.0f}" if "e" in text else text
    return f"{value:.1e}".replace("e-0", "e-").replace("e+0", "e")


def _amount(value: float, row: dict) -> str:
    """A difference with its unit; a relative one in percent."""
    if row["unit"] != "-":
        return f"{_number(value)} {'°' if row['unit'] == 'deg' else row['unit']}".replace(" °", "°")
    return f"{_number(100.0 * value)} %" if re.search(r"relative|share|less 1|of the largest", row["quantity"]) else _number(value)


def _quantity(row: dict) -> str:
    return row["quantity"].replace(" (relative)", "").replace("_", " ")


def answers(stored: dict) -> dict[str, dict[str, tuple[str, str]]]:
    """Each setting of the scenario with its answer (registry.answers)."""
    return registry.answers(settings_of_the_scenario(), stored["settings"]["program"], stored["settings"]["published"])


def by_case(stored: dict) -> dict[str, list[dict]]:
    found = collections.defaultdict(list)
    for row in stored["measured"]:
        found[CASE.match(row["case"]).group()].append(row)
    return dict(found)


def _versions() -> dict[str, list[str]]:
    """{program: what the reference files say that they were made with}."""
    found = collections.defaultdict(set)
    for path in sorted((ROOT / "tests" / "data" / "validation" / "external").glob("*.json")):
        program = json.loads(path.read_text(encoding="utf-8"))["program"]
        for name in _tools(program):
            found[name].add(re.sub(r" \(build.*\)", "", program))
    return {name: sorted(programs) for name, programs in found.items()}


def _names(programs) -> str:
    """The programs in a cell; a case without one is compared with a definition."""
    return ", ".join(sorted({"R" if p == "R 4" else p for p in programs})) or "its definition"


def _anchor(title: str) -> str:
    return "#" + re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-")


def page(stored: dict) -> str:
    """docs/validation.md."""
    cases, settings = by_case(stored), answers(stored)
    counts = collections.Counter(answer for fields in settings.values() for answer, _why in fields.values())
    total, tools, versions = sum(counts.values()), {p for r in stored["measured"] for p in r["programs"]}, _versions()
    no_result = counts["record"] + counts["run"]
    outside = counts["program"] + counts["published"] + counts["standard"]
    out = ["# Validation against other programs", "", GENERATED, "",
           "SpaceMissionStudio was compared with established programs that other people wrote, and with published values. "
           "This page shows each comparison, its result, and what could not be compared.", "",
           "**In short:**", "",
           f"- {len(cases)} comparisons with {len(tools)} outside programs and sources, for example GMAT of NASA, Orekit, Tudat, "
           f"CalculiX and ngspice. They measure {len(stored['measured'])} differences. All are within their limits.",
           f"- {len(registry.PUBLISHED_TESTS)} groups of tests compare with published values, such as the data sheets of real cameras "
           "and radars.",
           f"- The comparisons found {len(catalogue.FINDINGS)} faults and limits of the app. "
           f"{sum(f[3] == 'Fixed' for f in catalogue.FINDINGS)} are fixed. [The list](#faults-that-were-found) has all of them.",
           f"- A scenario has {total:,} settings. {no_result} of them change no result. Of the other {total - no_result}, {outside} "
           f"took part in a comparison, and {counts['own']} have only the project's own tests.", "",
           "**What this does not mean:** a comparison shows that two programs agree in the cases that were run. It is no proof for "
           "every case, and no certificate. The makers of the other programs did not check or approve SpaceMissionStudio. "
           "The [disclaimer](disclaimer.md) applies. Check your own results before you use them for a real mission.", "",
           "## How a comparison is done", "",
           "1. Both programs get the same inputs: the same orbit, spacecraft, constants and data files.",
           "2. The outside program calculates its own result. SpaceMissionStudio and Basilisk, its engine, take no part in that.",
           "3. The result is stored in the repository, with the program, its version and the inputs.",
           "4. A test runs SpaceMissionStudio and measures the largest difference. It fails if the difference is above a limit that "
           "the case sets. The tests run again with each change of the app.", "",
           "A comparison with Basilisk, or with the project's own code, does not count here. Both programs often read the same data, "
           "for example the same gravity field. So a comparison checks the calculation, and not the data.", "",
           "## Each feature", "",
           "| Feature | Compared in | Not compared with an outside program |", "|---|---|---|"]
    place = {case: title for title, listed in catalogue.AREAS.items() for case in listed}
    for feature, _requirements, listed, rest in catalogue.FEATURES:
        groups = collections.defaultdict(list)
        for case in listed.split():
            groups[place[case]].append(case)
        links = ", ".join(f"[{_range(found)}]({_anchor(title)})" for title, found in groups.items())
        out.append(f"| {feature} | {links or '-'} | {rest or '-'} |")
    out += ["", "## Results", "",
            "Each line gives the quantity that came nearest to its limit. "
            "[All measured differences](reference/validation-details.md) are on a page of their own."]
    for title, listed in catalogue.AREAS.items():
        out += ["", f"### {title}", "", "| Case | What | Compared with | Nearest to its limit | Largest difference | Limit |",
                "|---|---|---|---|---|---|"]
        for case, what in listed.items():
            rows = cases[case]
            worst = max(rows, key=_share)
            programs = _names(p for r in rows for p in r["programs"])
            out.append(f"| {case} | {what} | {programs} | {_quantity(worst)} | {_amount(worst['difference'], worst)} | "
                       f"{_amount(worst['tolerance'], worst)} |")
    out += ["", "## Published values", "",
            "These tests compare with numbers that others published. The documents of the payloads give the numbers side by side.", "",
            "| Whose values | Test |", "|---|---|"]
    out += [f"| {whose[0].upper() + whose[1:]} | [`{Path(test).name}`](../{test}) |"
            for test, (whose, _about) in registry.PUBLISHED_TESTS.items()]
    out += ["", "## Each setting", "",
            "[The list of all settings](reference/validation-details.md#each-setting) gives the answer for each one.", "",
            "| Answer | Settings |", "|---|---|"]
    out += [f"| {text} | {counts[answer]} |" for answer, text in ANSWERS.items()]
    out += ["", "## Faults that were found", "",
            "| Number | What was wrong | How much | Now |", "|---|---|---|---|"]
    out += [f"| {' | '.join(finding)} |" for finding in catalogue.FINDINGS]
    out += ["", "[Changes to computed results](changes.md) gives the values before and after each fix.", "",
            "## The outside programs", "",
            "Thank you to the people who made these programs and made them public. SpaceMissionStudio does not contain them. Only "
            "their results are in the repository. Names and trademarks belong to their owners.", "",
            "| Program | What it is, and who makes it | Used here as | Licence |", "|---|---|---|---|"]
    out += [f"| [{_names([name])}]({home}) | {what} | {'; '.join(versions.get(name, ())) or OTHER[name]} | {licence} |"
            for name, (what, licence, home) in catalogue.TOOLS.items()]
    out += ["", "Programs that could not be used here:", "",
            "- ESATAN-TMS and Thermal Desktop (SINDA), for heat: they need a licence that the project does not have.",
            "- DRAMA of ESA and DAS of NASA, for re-entry: one gets them on request only.",
            "- STK and FreeFlyer, for missions: they need a licence that the project does not have.",
            "- Horizons of JPL, for the places of planets: its server could not be reached.", "",
            "## Do it again", "",
            "- To run the comparisons: `python -m pytest tests/validation` in the folder `SpaceMissionStudio`. The stored results of the "
            "other programs are enough for that.",
            "- To make the results of the other programs again, see "
            "[the guide of the reference programs](../compliance/validation/external/README.md).", "",
            f"The differences on this page were measured on {stored['made_on']} with Basilisk {stored['basilisk']}.", ""]
    return "\n".join(out)


#: The program of a comparison whose stored results are older than the reference files.
OTHER = {"ERFA": "pyerfa, and the IERS 20 C04 series", "Vallado": "the example of 2004-04-06"}


def _range(cases: list[str]) -> str:
    """ "ORB-01 to ORB-06, ORB-11" from a list of cases in order."""
    runs: list[list[str]] = []
    for case in cases:
        letters, number = case.split("-")
        if runs and runs[-1][-1].split("-")[0] == letters and int(runs[-1][-1].split("-")[1]) + 1 == int(number):
            runs[-1].append(case)
        else:
            runs.append([case])
    return ", ".join(run[0] if len(run) == 1 else f"{run[0]}{' to ' if len(run) > 2 else ', '}{run[-1]}" for run in runs)


def details(stored: dict) -> str:
    """docs/reference/validation-details.md."""
    cases = by_case(stored)
    out = ["# Validation: all differences and settings", "", GENERATED, "",
           "This page has the details of [Validation against other programs](../validation.md): each measured difference, and the "
           "answer for each setting of a scenario. The [disclaimer](../disclaimer.md) applies.", "",
           "## Each difference", "", "A difference in percent is relative to the other program's value."]
    for title, listed in catalogue.AREAS.items():
        out += ["", f"### {title}", "", "| Case | Quantity | Largest difference | Limit | Compared with |", "|---|---|---|---|---|"]
        out += [f"| {row['case']} | {_quantity(row)} | {_amount(row['difference'], row)} | {_amount(row['tolerance'], row)} | "
                f"{_names(row['programs'])} |" for case in listed for row in cases[case]]
    out += ["", "## Each setting", "",
            "The names are those of the scenario file. [The list of the fields](../../compliance/docs/ICD_scenario_fields.md) tells "
            "what each one is.", "", "| Answer | What it means |", "|---|---|"]
    out += [f"| {answer} | {text} |" for answer, text in ANSWERS.items()]
    out += ["", "| Section | Answer | Settings | Why |", "|---|---|---|---|"]
    for name, fields in answers(stored).items():
        groups = collections.defaultdict(list)
        for field, answer in fields.items():
            groups[answer].append(field)
        for (answer, why), found in sorted(groups.items(), key=lambda item: list(ANSWERS).index(item[0][0])):
            out.append(f"| `{name}` | {answer} | {', '.join(f'`{f}`' for f in found)} | {why or '-'} |")
    return "\n".join([*out, ""])


def pages(stored: dict) -> dict[Path, str]:
    return {PAGE: page(stored), DETAILS: details(stored)}


def main(argv: list[str]) -> int:
    if argv == ["--tests"]:  # the tests that compare with published values
        print(*registry.PUBLISHED_TESTS)
        return 0
    if argv:
        store(Path(argv[0]))
    for path, text in pages(json.loads(RESULTS.read_text(encoding="utf-8"))).items():
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
