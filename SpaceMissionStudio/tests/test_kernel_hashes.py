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

"""The NAIF kernels are checked against the SHA-256 NAIF published (audit
2026-12 HF-O5): Basilisk's fetch records no checksum for them, so a
changed or damaged file would otherwise go unnoticed. `kernels-status`
warns; a run is not refused."""

import shutil
from pathlib import Path

from spacemissionstudio import cli
from spacemissionstudio.engine import kernels


def test_the_installed_kernels_are_the_published_ones():
    """Every installed NAIF kernel matches its published SHA-256 (HF-O5)."""
    for status in kernels.cached_statuses(kernels.DEFAULT_KERNELS):
        assert status.available, status.error
        assert status.warning is None, status.warning
    assert set(kernels.KNOWN_SHA256) == {k.value for k in kernels.DEFAULT_KERNELS}


def test_a_changed_kernel_is_reported(tmp_path):
    """A kernel whose bytes differ from the published file gets a warning (HF-O5)."""
    published = kernels.cached_path(kernels.DataFile.EphemerisData.naif0012)
    copy = tmp_path / "naif0012.tls"
    shutil.copyfile(published, copy)
    assert kernels.known_hash_warning("naif0012.tls", copy) is None
    copy.write_bytes(copy.read_bytes() + b"\n")
    warning = kernels.known_hash_warning("naif0012.tls", copy)
    assert warning and "not the file NAIF published" in warning


def test_a_file_without_a_recorded_hash_is_not_judged(tmp_path):
    """A file with no recorded hash gets no warning (HF-O5)."""
    other = tmp_path / "GGM03S.txt"
    other.write_text("x", encoding="utf-8")
    assert kernels.known_hash_warning("GGM03S.txt", other) is None


def test_kernels_status_prints_the_warning(monkeypatch, capsys):
    """`kernels-status` prints a kernel's hash warning (HF-O5)."""
    status = kernels.KernelStatus("naif0012", "naif0012.tls", Path("/x/naif0012.tls"), True, None, None,
                                  "naif0012.tls is not the file NAIF published")
    monkeypatch.setattr(kernels, "ensure_kernels", lambda: [status])
    assert cli.main(["kernels-status"]) == 0  # a warning, not a missing component
    assert "  WARN  naif0012.tls is not the file NAIF published" in capsys.readouterr().out
