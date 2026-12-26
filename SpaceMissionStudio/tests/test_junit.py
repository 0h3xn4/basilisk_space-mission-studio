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
"""The JUnit XML and Markdown writer of ``sil`` and ``fil test`` (FSW
review slice SW-13)."""

import xml.etree.ElementTree as ET

from spacemissionstudio.junit import TestCase, junit_xml, markdown_summary


def _cases():
    return [TestCase("passes", "group", 0.5), TestCase("fails", "group", failure="value 3 > 2\nmore lines"),
            TestCase("breaks | badly", "group", error="RuntimeError: \x01bad <tag> & \"quote\"", output="out\x02"),
            TestCase("later", "other", skipped="not yet")]


def test_the_xml_counts_each_outcome_and_keeps_each_message():
    """The suite counts failures, errors and skips; each case carries its
    message (first line as the attribute, all as the text) and output."""
    root = ET.fromstring(junit_xml("SIL run of sat-1", _cases(), {"spacecraft": "sat-1"}))
    suite = root.find("testsuite")
    assert (suite.get("tests"), suite.get("failures"), suite.get("errors"), suite.get("skipped")) == ("4", "1", "1",
                                                                                                    "1")
    assert suite.find("properties/property").get("value") == "sat-1"
    cases = {case.get("name"): case for case in suite.iter("testcase")}
    assert cases["passes"].get("time") == "0.500" and len(cases["passes"]) == 0
    assert cases["fails"].find("failure").get("message") == "value 3 > 2"
    assert cases["fails"].find("failure").text == "value 3 > 2\nmore lines"


def test_characters_xml_cannot_hold_are_left_out_and_the_rest_escaped():
    """Control characters would make the file unreadable: they go; markup
    characters are escaped and read back as they were."""
    text = junit_xml("suite", _cases())
    assert "\x01" not in text and "\x02" not in text
    case = [c for c in ET.fromstring(text).iter("testcase") if c.get("name") == "breaks | badly"][0]
    assert case.find("error").text == "RuntimeError: bad <tag> & \"quote\"" and case.find("system-out").text == "out"


def test_the_summary_gives_the_verdict_the_counts_and_one_row_per_case():
    """The Markdown summary heads with FAILED when anything failed, counts
    each outcome and escapes the table's pipes."""
    text = markdown_summary("Firmware tests", _cases())
    assert text.startswith("## Firmware tests: FAILED")
    assert "1 passed, 1 failed, 1 errors, 1 skipped." in text
    assert "| error | breaks \\| badly | group |" in text
    assert markdown_summary("All good", _cases()[:1]).startswith("## All good: PASSED")
