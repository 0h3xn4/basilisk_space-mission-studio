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
"""An installation without the C++ calculations, or with a library that does
not fit, uses the numpy code (decision CPP-7). ``cpp/tests/test_same_results.py``
compares the two where the library is built."""

import logging

import pytest

from spacemissionstudio import native


@pytest.fixture
def chosen(monkeypatch):
    """Looks for the library again, in a given file."""
    def look(path):
        monkeypatch.setenv("SMS_CORE_LIBRARY", str(path))
        native.core.cache_clear()
        return native.core()
    yield look
    monkeypatch.undo()
    native.core.cache_clear()


def test_a_missing_library_is_no_fault(chosen, tmp_path, caplog):
    """Without the library, core() is None and the log stays quiet."""
    assert chosen(tmp_path / "libsms_core.so") is None
    assert not caplog.records


def test_a_file_that_is_no_library_is_named_in_the_log(chosen, tmp_path, caplog):
    """A file that cannot be loaded gives None and a warning with its path."""
    path = tmp_path / "libsms_core.so"
    path.write_bytes(b"not a library")
    with caplog.at_level(logging.WARNING, logger="spacemissionstudio.native"):
        assert chosen(path) is None
    assert str(path) in caplog.text
