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

"""The notes of a release draft (packaging/release_notes.py): the layout,
the parts taken from the CHANGELOG, and the sizes and digests of the
built files."""

import hashlib
import importlib.util
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("release_notes", _ROOT / "packaging" / "release_notes.py")
release_notes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release_notes)

_CHANGELOG = """# Changelog

## 2.0.0 (2027-01-01)

A summary that
wraps over two lines.

- **A feature.** It does a thing
  over two lines.
  - a nested point
- **A fix.**

### Who should update

Everyone who flies
formations.

### Known limits

- **Something:** not done
  yet.

## 1.9.0 (2026-12-01)

- Older.
"""


def _files(folder: Path, version: str = "2.0.0") -> dict:
    names = {
        "deb": f"spacemissionstudio_{version}_amd64.deb",
        "setup": f"spacemissionstudio-{version}-setup.exe",
        "wheel": f"spacemissionstudio-{version}-py3-none-any.whl",
        "sdist": f"spacemissionstudio-{version}.tar.gz",
    }
    for index, name in enumerate(names.values()):
        (folder / name).write_bytes(bytes([index]) * (2_000_000 + index))
    return {key: folder / name for key, name in names.items()}


def test_the_changelog_section_splits_into_summary_own_sections_and_news():
    """The paragraphs before the first item are the summary; "Who should
    update" and "Known limits" are taken out; the rest is what is new.
    Wrapped lines are joined, nested items keep their own line, and the
    next release's section is not included."""
    parts = release_notes.changelog_section(_CHANGELOG, "2.0.0")
    assert parts["summary"] == "A summary that wraps over two lines."
    assert parts["Who should update"] == "Everyone who flies formations."
    assert parts["new"] == "- **A feature.** It does a thing over two lines.\n  - a nested point\n- **A fix.**"
    assert parts["Known limits"] == "- **Something:** not done yet."
    assert "Older" not in "".join(parts.values())


def test_a_version_without_a_changelog_section_is_refused():
    """The workflow stops rather than publish notes without the changes."""
    with pytest.raises(release_notes.NotesError, match=r"## 3\.0\.0 \(date\)"):
        release_notes.changelog_section(_CHANGELOG, "3.0.0")


def test_unwrap_keeps_code_blocks_tables_headings_and_paragraph_breaks():
    """Only prose lines are joined."""
    text = "One\ntwo.\n\nThree.\n\n```bash\nsudo apt\ninstall\n```\n| a | b |\n|---|---|\n### Head\n1. first\n   more"
    assert release_notes.unwrap(text) == (
        "One two.\n\nThree.\n\n```bash\nsudo apt\ninstall\n```\n| a | b |\n|---|---|\n### Head\n1. first more")


def test_the_notes_have_every_section_with_the_files_sizes_and_digests(tmp_path):
    """Summary, who should update, downloads, install, the installers'
    SHA-256, what's new, contents, checks and known limits, in that order;
    sizes and digests are those of the files, the run is linked, and the
    release's own known limits follow the standing ones."""
    files = _files(tmp_path)
    notes = release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", _CHANGELOG)
    headings = [line for line in notes.splitlines() if line.startswith("## ")]
    assert headings == ["## Who should update", "## Downloads", "## Install or upgrade", "## Check your download",
                        "## What's new", "## What the installers contain", "## How this release was checked",
                        "## Known limits"]
    assert notes.startswith("A summary that wraps over two lines.\n")
    for key in ("deb", "setup"):
        assert hashlib.sha256(files[key].read_bytes()).hexdigest() in notes
    assert "| `spacemissionstudio-2.0.0-setup.exe` | 2.0 MB |" in notes
    assert "sudo apt install ./spacemissionstudio_2.0.0_amd64.deb" in notes
    assert "([run](https://example.invalid/runs/7))" in notes
    limits = notes.split("## Known limits")[1]
    assert limits.index("SmartScreen") < limits.index("not done yet")


def test_the_notes_name_the_bundled_versions_and_the_data_left_out(tmp_path):
    """Python, Basilisk and PySide6 come from the files the installers are
    built from. The notes said until 2.34.0 that the installers hold the
    Earth's gravity field, the albedo maps and the space weather, which
    they leave out (Q-02)."""
    versions = release_notes.bundled_versions()
    assert versions["basilisk"] == "2.13.0"
    assert versions["python"].startswith("3.14.")
    _files(tmp_path)
    notes = release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", _CHANGELOG)
    assert f"Basilisk {versions['basilisk']}" in notes
    contents = notes.split("## What the installers contain")[1].split("\n## ")[0]
    held, _, fetched = contents.partition("**Fetched on the first start:**")
    for data in ("the Earth's gravity field", "albedo maps", "atmosphere tables", "space weather"):
        assert data in fetched and data not in held


def test_a_missing_release_file_is_named(tmp_path):
    """Notes are never written for a release that lacks one of its files."""
    files = _files(tmp_path)
    files["setup"].unlink()
    with pytest.raises(release_notes.NotesError, match="setup.exe"):
        release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", _CHANGELOG)


def test_the_notes_of_a_release_without_the_windows_setup(tmp_path, monkeypatch):
    """Decision WIN-1: the notes of a listed version need no setup program,
    name none, and give the reason of the list."""
    files = _files(tmp_path)
    files["setup"].unlink()
    monkeypatch.setattr(release_notes, "windows_setup_reason", lambda version, root: "It comes later.")
    notes = release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", _CHANGELOG)
    assert "| Windows 10 or 11, x64 | No setup program yet | |" in notes
    assert "**Windows:** this release has no setup program yet. It comes later." in notes
    assert "| Checksums | `SHA256SUMS-linux` | |" in notes
    for text in ("setup.exe", "SHA256SUMS-windows", "SmartScreen", "Get-FileHash", "installed the setup"):
        assert text not in notes


def test_the_command_writes_the_notes_or_says_what_is_missing(tmp_path, capsys):
    """Exit status 0 with the notes on standard output; 1 with the reason."""
    _files(tmp_path)
    changelog = tmp_path / "CHANGELOG.md"
    changelog.write_text(_CHANGELOG, encoding="utf-8")
    common = ["--files", str(tmp_path), "--run-url", "https://example.invalid/runs/7", "--changelog", str(changelog)]
    assert release_notes.main(["--version", "2.0.0", *common]) == 0
    assert "## Downloads" in capsys.readouterr().out
    assert release_notes.main(["--version", "9.9.9", *common]) == 1
    assert "no section '## 9.9.9 (date)'" in capsys.readouterr().err


def test_the_current_changelog_renders_for_its_newest_release(tmp_path):
    """The CHANGELOG in this checkout parses: its newest section gives
    notes with a summary and the changes."""
    changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    newest = next(line for line in changelog.splitlines() if line.startswith("## ") and "(" in line)
    version = newest[3:].split(" (")[0]
    _files(tmp_path, version)
    notes = release_notes.render(version, tmp_path, "https://example.invalid/runs/7", changelog)
    assert "## What's new" in notes and notes.split("\n", 1)[0].strip()


def test_the_bills_of_materials_are_listed_when_built(tmp_path):
    """The installers' CycloneDX files are a download row, and the
    contents say the packages were installed hash-checked."""
    _files(tmp_path)
    for name in ("spacemissionstudio_2.0.0_amd64.cdx.json", "spacemissionstudio-2.0.0-setup.cdx.json"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    notes = release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", _CHANGELOG)
    assert ("| Software bill of materials (CycloneDX 1.6) | `spacemissionstudio_2.0.0_amd64.cdx.json`, "
            "`spacemissionstudio-2.0.0-setup.cdx.json` | |") in notes
    assert "installed hash-checked" in notes


def test_the_changelog_links_lead_to_the_release_tag(tmp_path):
    """A relative link of the CHANGELOG leads nowhere on a release page:
    each points at the file as the release's tag holds it, including one
    that leaves the SpaceMissionStudio folder. Web addresses and anchors
    stay as they are, and so do the closing links."""
    changelog = _CHANGELOG.replace(
        "- **A fix.**",
        "- **A fix.** See [`LICENSE`](LICENSE), [limits](docs/reference/limitations.md), "
        "[policy](../SECURITY.md), [site](https://example.invalid/x) and [below](#known-limits).")
    _files(tmp_path)
    notes = release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", changelog)
    tag = f"{release_notes.REPOSITORY_URL}/blob/spacemissionstudio-v2.0.0"
    assert f"[`LICENSE`]({tag}/SpaceMissionStudio/LICENSE)" in notes
    assert f"[limits]({tag}/SpaceMissionStudio/docs/reference/limitations.md)" in notes
    assert f"[policy]({tag}/SECURITY.md)" in notes
    assert "[site](https://example.invalid/x)" in notes and "[below](#known-limits)" in notes
    assert f"[`CHANGELOG.md`]({tag}/SpaceMissionStudio/CHANGELOG.md)" in notes
    assert "/blob/develop/" not in notes


def test_the_notes_list_no_pdf_download_and_say_the_installers_carry_them(tmp_path):
    """Decision PDF-29: the release attaches no PDF, so the downloads have
    no documents row, even when a PDF lies in the folder, and the checksum
    row names only the two files. "What the installers contain" says
    where the PDF editions are installed, with their count."""
    _files(tmp_path)
    for name in ("SMS-UM.pdf", "SMS-SRS.pdf"):
        (tmp_path / name).write_bytes(b"%" * 1_000)
    notes = release_notes.render("2.0.0", tmp_path, "https://example.invalid/runs/7", _CHANGELOG)
    downloads = notes.split("## Downloads", 1)[1].split("\n## ", 1)[0]
    assert "PDF" not in downloads and "SMS-" not in downloads
    assert "| Checksums | `SHA256SUMS-linux`, `SHA256SUMS-windows` | |" in downloads
    contents = notes.split("## What the installers contain", 1)[1].split("\n## ", 1)[0]
    versions = release_notes.bundled_versions()
    assert f"Windows: Python {versions['windows_python']}, PySide6 {versions['windows_pyside6']}" in contents
    assert len(release_notes.pdf_editions()) == 22
    assert "- **Documents:** the 22 PDF editions, from the User Manual to the ECSS documents" in contents
    assert "`/usr/share/doc/spacemissionstudio/pdf/`" in contents
    assert "SpaceMissionStudio Documents (PDF)" in contents and "Help › **PDF documents**" in contents
