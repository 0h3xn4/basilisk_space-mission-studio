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
"""CI restores the reference data from the Actions cache, checks it and
downloads only what is missing (scripts/ci_reference_data.py and
.github/actions/sms-reference-data, decision CI-9): on 2026-12-25 two
test jobs stopped on a download before any test."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _ROOT / "scripts" / "ci_reference_data.py"
_GITHUB = _ROOT.parent / ".github"
_ACTION = _GITHUB / "actions" / "sms-reference-data" / "action.yml"


@pytest.fixture(scope="module")
def refdata():
    spec = importlib.util.spec_from_file_location("smstudio_ci_reference_data", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_file_that_matches_its_checksum_is_kept_and_one_that_differs_is_deleted(refdata, tmp_path):
    """A restored file with the right SHA-256 stays; one with another
    SHA-256 is deleted, so the download that follows fetches it again. A
    file with no recorded checksum stays; a missing one is reported."""
    good, bad, unknown = tmp_path / "good.bsp", tmp_path / "bad.bsp", tmp_path / "unknown.txt"
    good.write_bytes(b"kernel")
    bad.write_bytes(b"truncated")
    unknown.write_bytes(b"anything")
    absent = tmp_path / "absent.tpc"
    kept, deleted, missing = refdata.check_files([
        (good, hashlib.sha256(b"kernel").hexdigest()),
        (bad, hashlib.sha256(b"kernel").hexdigest()),
        (unknown, None),
        (absent, "0" * 64),
    ])
    assert kept == [good, unknown] and deleted == [bad] and missing == [absent]
    assert good.exists() and not bad.exists() and unknown.exists()


def test_a_checksum_with_pooch_s_algorithm_prefix_is_read(refdata, tmp_path):
    """Basilisk's registry can name the algorithm ("md5:..."): the file is
    checked with that algorithm."""
    data = tmp_path / "GGM03S.txt"
    data.write_bytes(b"gravity")
    kept, deleted, _ = refdata.check_files([(data, "md5:" + hashlib.md5(b"gravity").hexdigest())])  # noqa: S324
    assert kept == [data] and deleted == []
    kept, deleted, _ = refdata.check_files([(data, "sha256:" + "0" * 64)])
    assert kept == [] and deleted == [data]


def test_the_files_of_a_manifest_are_checked_against_the_checksums_it_recorded(refdata, tmp_path):
    """The Earth orientation and small-body commands record each installed
    file's SHA-256 in manifest.json: those are the checksums used. A broken
    manifest gives no file."""
    kernel = tmp_path / "eros_1900_2100.bsp"
    kernel.write_bytes(b"eros")
    (tmp_path / "manifest.json").write_text(json.dumps([
        {"body": "eros", "path": str(kernel), "sha256": hashlib.sha256(b"eros").hexdigest()},
        {"body": "broken"},
    ]), encoding="utf-8")
    assert refdata.manifest_entries(tmp_path) == [(kernel, hashlib.sha256(b"eros").hexdigest())]
    (tmp_path / "manifest.json").write_text("{not json", encoding="utf-8")
    assert refdata.manifest_entries(tmp_path) == []


@pytest.mark.skipif(not _ACTION.is_file(), reason="the repository's actions are not here")
def test_the_action_restores_checks_downloads_and_saves_in_that_order():
    """The action restores the cache, checks the files, then runs each
    download (through scripts/retry_download.py), and saves the cache only
    when the exact key missed."""
    text = _ACTION.read_text(encoding="utf-8")
    text = text[text.index("\nruns:"):]  # the steps, not the comment above them
    order = [text.index(marker) for marker in (
        "actions/cache/restore@", "ci_reference_data.py verify", "spacemissionstudio kernels-status",
        "spacemissionstudio earth-orientation --fetch", "spacemissionstudio small-bodies --fetch",
        "actions/cache/save@")]
    assert order == sorted(order)
    assert "if: steps.cache.outputs.cache-hit != 'true'" in text
    assert "key: ${{ steps.cache.outputs.cache-primary-key }}" in text
    assert "restore-keys:" in text and "%G-W%V" in text  # a new key each ISO week, the last one restored


@pytest.mark.skipif(not _ACTION.is_file(), reason="the repository's actions are not here")
def test_every_test_job_takes_its_reference_data_through_the_action():
    """The Linux test shards and the Windows platform shards of
    spacemissionstudio.yml, the crash loop and the latest-dependencies run
    use the action; none downloads the files itself."""
    uses = {}
    for name in ("spacemissionstudio.yml", "spacemissionstudio-crash-loop.yml", "spacemissionstudio-latest-deps.yml"):
        text = (_GITHUB / "workflows" / name).read_text(encoding="utf-8")
        uses[name] = text.count("uses: ./.github/actions/sms-reference-data")
        assert not re.search(r"spacemissionstudio (kernels-status|earth-orientation --fetch|small-bodies --fetch)",
                             text), name
    assert uses == {"spacemissionstudio.yml": 2, "spacemissionstudio-crash-loop.yml": 2,
                    "spacemissionstudio-latest-deps.yml": 1}


@pytest.mark.skipif(not _ACTION.is_file(), reason="the repository's actions are not here")
def test_every_installer_build_gets_the_cached_reference_data_and_may_do_without():
    """CI-10: each job that runs packaging/bundle_python.py (the Windows
    installer, the release's .deb and setup program) runs the action first
    and gives its folders to the build step. The action and the install
    before it may fail: the build then downloads, as before."""
    jobs = 0
    for name in ("spacemissionstudio-windows-installer.yml", "spacemissionstudio-release.yml"):
        text = (_GITHUB / "workflows" / name).read_text(encoding="utf-8")
        for build in ("packaging\\bundle_python.py", "packaging/build_deb.sh"):
            for match in re.finditer(re.escape(build), text):
                step = text[text.rindex("      - name:", 0, match.start()):match.start()]
                job = text[[head.start() for head in re.finditer(r"\n  [a-z_-]+:\n", text[:match.start()])][-1]:
                           match.start()]
                action = job.rindex("uses: ./.github/actions/sms-reference-data")
                assert "SMS_SUPPORT_DATA_SEED: ${{ steps.reference.outputs.support_data }}" in step, (name, build)
                assert "SMS_EARTH_ORIENTATION_SEED: ${{ steps.reference.outputs.earth_orientation }}" in step
                before = job[job.rindex("      - name:", 0, action):action]
                assert "id: reference" in before and "continue-on-error: true" in before, (name, build)
                tool = job[job.index("id: tool"):action]
                assert "continue-on-error: true" in tool, (name, build)
                jobs += 1
    assert jobs == 3


@pytest.mark.skipif(not _ACTION.is_file(), reason="the repository's actions are not here")
def test_the_action_gives_its_folders_to_the_step_after_it():
    """The release and installer builds read the folders from the action's
    outputs (CI-10)."""
    text = _ACTION.read_text(encoding="utf-8")
    assert "value: ${{ steps.where.outputs.support_data }}" in text
    assert "value: ${{ steps.where.outputs.earth_orientation }}" in text
