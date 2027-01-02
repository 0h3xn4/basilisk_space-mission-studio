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
"""The writing standard (``docs/developer/writing-style.md``, decision
DOC-1): the documents in :data:`CHECKED` pass ``scripts/check_writing.py``
(sentence length, paragraph length, the words not to use, "›" in paths).

A later rewrite adds its documents to :data:`CHECKED`, a group at a time.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

_TOOL = Path(__file__).resolve().parent.parent
_REPO = _TOOL.parent

# Group 1, the first-contact documents (decision DOC-1). Paths relative to
# the SpaceMissionStudio folder; the root README is checked down to its
# "Original Basilisk README" heading.
GROUP_1 = (
    "../README.md",
    "README.md",
    "GETTING_STARTED.md",
    "../.github/CONTRIBUTING.md",
    "../.github/SUPPORT.md",
    "docs/start-here.md",
    "docs/space-basics.md",
    "docs/getting-started.md",
    "docs/faq.md",
    "docs/tips.md",
    "docs/troubleshooting.md",
    "docs/glossary.md",
    "docs/sources.md",
    "docs/disclaimer.md",
    "docs/README.md",
    "docs/pdf/README.md",
    "docs/developer/writing-style.md",
    "examples/README.md",
    "spacemissionstudio/scenarios/templates/README.md",
    "packaging/README.md",
    "spacemissionstudio/data/spaceweather/README.md",
)
# Group 2, the how-to guides (decision DOC-16).
GROUP_2 = (
    "docs/user-manual/README.md",
    "docs/user-manual/3d-model.md",
    "docs/user-manual/3d-view.md",
    "docs/user-manual/attitude-and-hardware.md",
    "docs/user-manual/budgets.md",
    "docs/user-manual/build-your-own-scenario.md",
    "docs/user-manual/cfs.md",
    "docs/user-manual/change-history.md",
    "docs/user-manual/command-line.md",
    "docs/user-manual/customize-a-template.md",
    "docs/user-manual/flight-software-and-sil.md",
    "docs/user-manual/flight-software-in-c.md",
    "docs/user-manual/ground-link.md",
    "docs/user-manual/idm-cic.md",
    "docs/user-manual/lifetime-and-budget.md",
    "docs/user-manual/mission-sequence.md",
    "docs/user-manual/model-analyses.md",
    "docs/user-manual/monte-carlo.md",
    "docs/user-manual/operations.md",
    "docs/user-manual/optical-navigation.md",
    "docs/user-manual/orbit-files.md",
    "docs/user-manual/orbit-keeping-and-formations.md",
    "docs/user-manual/plugins.md",
    "docs/user-manual/project-file.md",
    "docs/user-manual/power-link-and-data.md",
    "docs/user-manual/project-configuration.md",
    "docs/user-manual/read-the-results.md",
    "docs/user-manual/reference-data.md",
    "docs/user-manual/roe-formation.md",
    "docs/user-manual/run-a-template.md",
    "docs/user-manual/see-the-pipeline.md",
    "docs/user-manual/small-body-navigation.md",
    "docs/user-manual/sweep.md",
    "docs/user-manual/solve.md",
    "docs/user-manual/thermal.md",
    "docs/user-manual/trace-a-number.md",
)
# Group 3, the User Manual (decision DOC-23).
GROUP_3 = (
    "USER_MANUAL.md",
)
# Group 4, the model pages (decision DOC-10): docs/models/. The equations,
# symbols, units, numbers and sources stay exact; the prose follows the standard.
GROUP_4 = (
    "docs/models/README.md",
    "docs/models/constants.md",
    "docs/models/dynamics-run-control.md",
    "docs/models/environment-and-data.md",
    "docs/models/explain.md",
    "docs/models/flight-software-and-navigation.md",
    "docs/models/lifetime.md",
    "docs/models/link-data-and-power.md",
    "docs/models/materials.md",
    "docs/models/model-analyses.md",
    "docs/models/monte-carlo-statistics.md",
    "docs/models/operations.md",
    "docs/models/orbit-control.md",
    "docs/models/pre-run-checks.md",
    "docs/models/propellant-budget.md",
    "docs/models/radiation-dose.md",
    "docs/models/reading-results.md",
    "docs/models/reentry.md",
    "docs/models/roe-formation.md",
    "docs/models/scenario-limits.md",
    "docs/models/thermal.md",
    "docs/models/trapped-radiation.md",
    "docs/models/value-marks.md",
    "docs/models/wheel-jitter.md",
    "docs/models/payloads.md",
    "docs/models/payload-altimeter.md",
    "docs/models/payload-camera.md",
    "docs/models/payload-infrared.md",
    "docs/models/payload-occultation.md",
    "docs/models/payload-radar.md",
    "docs/models/payload-receiver.md",
    "docs/models/payload-surveillance.md",
    "docs/models/payload-broadband.md",
    "docs/models/firmware-in-the-loop.md",
    "docs/models/how-spacemissionstudio-computes.md",
)
# Group 4, the rest: the reference pages and the API page (decision DOC-30).
GROUP_4B = (
    "docs/api.md",
    "docs/reference/README.md",
    "docs/reference/capabilities.md",
    "docs/reference/data-and-standards.md",
    "docs/reference/feature-access.md",
    "docs/reference/io-formats.md",
    "docs/reference/limitations.md",
    "docs/reference/network.md",
    "docs/reference/template-coverage.md",
)
# Group 5, the developer documents (decision DOC-40). The shortcut
# table of docs/DESIGN.md and the release records of releasing.md are
# between the off and on markers (decision DOC-41).
GROUP_5 = (
    "CONTRIBUTING.md",
    "docs/DESIGN.md",
    "docs/developer/README.md",
    "docs/developer/architecture.md",
    "docs/developer/firmware-in-the-loop-design.md",
    "docs/developer/idm-cic-integration.md",
    "docs/developer/json-editor.md",
    "docs/developer/model-analyses-decisions.md",
    "docs/developer/model-analyses-design.md",
    "docs/developer/model-analyses-progress.md",
    "docs/developer/model-analyses-sources.md",
    "docs/developer/monte-carlo-plan.md",
    "docs/developer/operations-planning-decisions.md",
    "docs/developer/operations-planning-design.md",
    "docs/developer/operations-planning-progress.md",
    "docs/developer/pointing-error-budget-design.md",
    "docs/developer/releasing.md",
    "docs/developer/system-budget-decisions.md",
    "docs/developer/system-budget-merge-design.md",
    "docs/developer/system-budget-phase1-design.md",
    "docs/developer/thermal-decisions.md",
    "docs/developer/thermal-design.md",
    "docs/developer/thermal-progress.md",
    "docs/developer/transparency-design.md",
    "docs/developer/upstream-sync.md",
    "docs/developer/windows-views-design.md",
    "packaging/legal/README.md",
    "packaging/legal/texts/qt/README.md",
    "tests/data/ccsds/README.md",
    "tests/README.md",
    "scripts/README.md",
    "docs/ui/README.md",
    "spacemissionstudio/README.md",
)
# Group 6, the compliance documents rewritten for their PDF edition
# (decisions PDF-7 and PDF-17). Their tables keep their own form; the
# prose follows the standard.
GROUP_6 = tuple(f"compliance/docs/{name}.md" for name in (
    "ICD", "SRS", "CSD", "SDD", "SUM", "SDP", "SPAP", "SMP", "SVerP", "SValP", "SUITP", "SVS", "SVR", "SRF",
    "SPAMR", "SRelD"))
CHECKED = GROUP_1 + GROUP_2 + GROUP_3 + GROUP_4 + GROUP_4B + GROUP_5 + GROUP_6


def _checker():
    spec = importlib.util.spec_from_file_location("check_writing", _TOOL / "scripts" / "check_writing.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up
    spec.loader.exec_module(module)
    return module


check_writing = _checker()


@pytest.mark.parametrize("document", CHECKED)
def test_the_document_follows_the_writing_standard(document):
    """Each checked document has no sentence over the limits, no paragraph
    of more than six sentences, no word of the "do not use" list and no
    path written with ">"."""
    findings = check_writing.check_file(_TOOL / document)
    assert [str(finding) for finding in findings] == []


def test_the_standard_lists_the_words_not_to_use():
    """The check reads its word list from the standard's table, with each
    variant on its own."""
    words = check_writing.banned_words()
    assert words["sidebar"] == "navigation rail" and words["nav bar"] == "navigation rail"
    assert "e.g." in words and "click on" in words


def test_the_check_finds_long_sentences_banned_words_and_arrow_paths(tmp_path):
    """A procedure step of 21 words, a description of 26 words, a banned
    word and a ">" path are each reported, on their line."""
    step = "1. " + " ".join(["Click"] + ["word"] * 20) + "."
    description = " ".join(["The"] + ["value"] * 25) + "."
    page = tmp_path / "page.md"
    page.write_text(f"# Title\n\n{step}\n\n{description}\n\nOpen the sidebar.\n\nGo to **Settings > About**.\n",
                    encoding="utf-8")
    messages = [(finding.line, finding.message.split(" (")[0].split(":")[0]) for finding in
                check_writing.check_file(page)]
    assert messages == [(3, "procedure sentence of 21 words"), (5, "description sentence of 26 words"),
                        (7, '"sidebar"'), (9, 'a path written with ">"')]


def test_the_check_skips_code_tables_quotes_links_and_the_basilisk_readme(tmp_path):
    """Code blocks, code spans, tables, block quotes, link-only lines, the
    lines between the off and on markers and the text under "# Original
    Basilisk README" are not checked."""
    long = " ".join(["word"] * 40) + "."
    page = tmp_path / "page.md"
    page.write_text("\n".join([
        "# Title", "", "```text", long, "```", "", f"| {long} | x |", "", f"> {long} sidebar", "",
        "**Next:** [One](one.md) · [Two](two.md)", "", "Use `a > b` and `e.g.` in code.", "",
        "<!-- check-writing: off -->", long, "<!-- check-writing: on -->", "",
        "# Original Basilisk README", "", long, "Open the sidebar.", ""]), encoding="utf-8")
    assert check_writing.check_file(page) == []


def test_abbreviations_and_version_numbers_do_not_end_a_sentence(tmp_path):
    """Abbreviations with a full stop and version numbers such as 2.16.0
    stay in their sentence; a full stop after a possessive version ends
    one."""
    page = tmp_path / "page.md"
    page.write_text("The guideline Sec. 5.9 and EUPL v. 1.2 and Dr. T.S. Kelso and 2.16.0 are here.\n",
                    encoding="utf-8")
    sentences = check_writing._sentences(page.read_text(encoding="utf-8"), at_semicolons=True)
    assert len(sentences) == 1
    assert len(check_writing._sentences("It is 2.14.1's. The next one.", at_semicolons=True)) == 2


def test_the_root_readme_keeps_the_basilisk_readme_below_its_heading():
    """The check stops at the Basilisk part of the root README, which stays
    as upstream wrote it."""
    lines = check_writing._checked_lines(_REPO / "README.md")
    text = (_REPO / "README.md").read_text(encoding="utf-8")
    assert "# Original Basilisk README" in text
    assert "<!-- BEGIN UPSTREAM README -->" not in lines
