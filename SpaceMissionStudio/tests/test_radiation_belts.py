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
"""NASA's belt maps AP8 and AE8 (engine.radiation_belts), idea I42-15: the
flux against a transcription of NASA's own routines, the installed files,
and the download of AE8 (from a fake server: no test holds AE8's data)."""

import contextlib
import dataclasses
import hashlib
import io
import urllib.error
import zlib

import numpy as np
import pytest

from spacemissionstudio import network
from spacemissionstudio.engine import geodesy, magnetic_shell
from spacemissionstudio.engine import radiation_belts as belts
from spacemissionstudio.engine import reference_data


# -- NASA's TRARA2, in its own order ----------------------------------------------------------------

def _shells(deck_values: list) -> list:
    """Per energy, the words of its L blocks, as NASA's routine walks them."""
    out, i = [], 0
    while deck_values[i] > 0:
        out.append(deck_values[i + 2:i + deck_values[i]])
        i += deck_values[i]
    return out


def _trara2(words: list, l_scaled: int, b_scaled: int) -> float:
    """The scaled log flux at one point: NASA's TRARA2 (J. Stein, 1971;
    public domain, CC0), with its walk along the two curves in turn. Its
    search for a later start, which only saves time, is left out."""
    i1 = i2 = n1 = 0
    while True:
        n2 = words[i2]
        if words[i2 + 1] > l_scaled:
            break
        i1, n1, i2 = i2, n2, i2 + n2
    if n1 < 4 and n2 < 4:
        return 0.0
    if words[i2 + 2] <= words[i1 + 2]:
        i1, i2, n1, n2 = i2, i1, n2, n1
    f1, f2 = float(words[i1 + 2]), float(words[i2 + 2])
    share = (l_scaled - words[i1 + 1]) / (words[i2 + 1] - words[i1 + 1])
    j1 = j2 = 3
    d1, d2 = (float(words[i1 + 3]) if n1 >= 4 else 0.0), float(words[i2 + 3])
    before_b, before_f = 0.0, f1 + (f2 - f1) * share
    k1, k2 = d1, d2
    f2 -= 256.0
    s2 = f2 / k2
    if n1 >= 4:
        f1 -= 256.0
        s1 = f1 / k1
    else:
        s1 = -900000.0
    while True:
        if s1 >= s2:
            other = ((f2 / 256.0) * d2 + k2) / ((d2 / 256.0) * s1 + 1.0)
            b = k1 + (other - k1) * share
            f = b * s1
        else:
            other = ((f1 / 256.0) * d1 + k1) / ((d1 / 256.0) * s2 + 1.0)
            b = other + (k2 - other) * share
            f = b * s2
        if b >= b_scaled:
            break
        before_b, before_f = b, f
        if s1 >= s2:
            if j1 >= n1 - 1:
                return 0.0
            j1 += 1
            d1 = float(words[i1 + j1])
            f1, k1 = f1 - 256.0, k1 + d1
            s1 = f1 / k1
        else:
            if j2 >= n2 - 1:
                return 0.0
            j2 += 1
            d2 = float(words[i2 + j2])
            f2, k2 = f2 - 256.0, k2 + d2
            s2 = f2 / k2
    if b < before_b + 1e-20:
        return 0.0
    return max(before_f + (f - before_f) * (b_scaled - before_b) / (b - before_b), 0.0)


@pytest.mark.parametrize("key", ["ap8min", "ap8max"])
def test_the_flux_is_nasas_routine(key):
    """At 1,500 points of both proton maps and at five of the maps' own
    energies, the flux is that of NASA's routine TRARA2, zeros included."""
    rng = np.random.default_rng(8)
    n = 1500
    l_shell = rng.uniform(1.05, 7.0, n)
    b_over_b0 = 1.0 + rng.exponential(1.0, n) * rng.choice([0.05, 0.5, 5.0, 60.0], n)
    belt = belts.load(key)
    _scales, words = belts._parse_cards(belts.map_path(key).read_text(encoding="ascii"))
    per_energy = _shells(words + [0])
    chosen = [0, 5, 9, 13, 19]
    flux = belt.flux(b_over_b0, l_shell, [belt.energies_mev[k] for k in chosen])
    expected = np.array([[10.0 ** (_trara2(per_energy[k], int(one_l * 2048), int((b - 1.0) * 2048)) / 1024.0)
                          for k in chosen] for one_l, b in zip(l_shell, b_over_b0)])
    expected[expected < belts.FLUX_FLOOR] = 0.0
    assert (expected > 0.0).sum() > 1000 and (expected == 0.0).sum() > 1000
    assert flux == pytest.approx(expected, rel=1e-9)


def test_between_two_energies_the_log_flux_is_linear():
    """At an energy of the map the flux is the map's; between two, the log
    flux is linear in the energy; an energy the map does not have is refused."""
    belt = belts.load("ap8max")
    assert (belt.energies_mev[0], belt.energies_mev[-1], len(belt.energies_mev)) == (0.1, 400.0, 20)
    at = belt.flux([1.3], [1.6], [10.0, 12.0, 15.0])[0]
    assert np.log10(at[1]) == pytest.approx(np.log10(at[0]) + (np.log10(at[2]) - np.log10(at[0])) * 2.0 / 5.0)
    for energy in (0.05, 500.0):
        with pytest.raises(ValueError, match="AP8 MAX covers 0.1 to 400 MeV"):
            belt.flux([1.0], [2.0], [energy])


def test_no_flux_outside_the_belt():
    """Below the belt, above it, in the loss cone, and on a line without an L, the flux is 0."""
    flux = belts.load("ap8min").flux([1.0, 1.0, 1e6, np.inf, np.nan], [1.0, 15.0, 2.0, np.inf, np.nan], [1.0])
    assert np.all(flux == 0.0)


def _least_field(field, point: np.ndarray) -> float:
    """[G] The least field on the line through ``point`` [Earth radii]: small Runge-Kutta 4 steps towards it."""
    def along(x: np.ndarray) -> np.ndarray:
        b = field(x[None, :])[0]
        return b / np.linalg.norm(b)

    def strength(x: np.ndarray) -> float:
        return float(np.linalg.norm(field(x[None, :])[0]))

    h = 0.005 if strength(point + 0.005 * along(point)) < strength(point) else -0.005  # [Earth radii]
    x, least = point, strength(point)
    while True:
        k1 = along(x)
        k2 = along(x + 0.5 * h * k1)
        k3 = along(x + 0.5 * h * k2)
        x = x + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + along(x + h * k3))
        if strength(x) >= least:
            return least
        least = strength(x)


def test_the_flux_of_nasas_own_example():
    """The example of NASA's package radbelt (its README): protons above 20
    MeV, solar maximum, 45 deg W, 30 deg S, 500 km, 2021-03-01, in the
    field of the date, 2642.5 /cm^2/s. NASA's code takes B0 as the least
    field on the traced line: with that B0 ours agrees within 2 %. The app
    takes B0 = M / L^3, as the maps do, which gives 10 % less here."""
    r = geodesy.geodetic_to_pcpf(np.radians(-30.0), np.radians(-45.0), 500e3) / 1e3
    point = r / magnetic_shell.REFERENCE_RADIUS_KM
    field = magnetic_shell.InternalField.igrf(magnetic_shell.decimal_year("2021-03-01"))
    moment = field.dipole_moment_gauss
    strength, l_shell = magnetic_shell.magnetic_shell(field, point[None, :], moment)
    belt = belts.load("ap8max")
    of_nasas_code = belt.flux(strength / _least_field(field, point), l_shell, [20.0])[0, 0]
    assert of_nasas_code == pytest.approx(2642.50268555, rel=0.02)
    of_the_maps = belt.flux(strength * l_shell ** 3 / moment, l_shell, [20.0])[0, 0]
    assert of_the_maps / of_nasas_code == pytest.approx(0.90, abs=0.03)


# -- AE8: a fake package on a fake server --------------------------------------------------------------

def _table_text() -> str:
    """AP8 MAX in the form of AE8's files: a stand-in, not AE8."""
    scales, words = belts._parse_cards(belts.map_path("ap8max").read_text(encoding="ascii"))
    lines = [" ".join(str(value) for value in (7, 4, 1970, *(int(scale) for scale in scales), len(words)))]
    lines += [" " + "".join(f"{word:6d}" for word in words[k:k + 12]) for k in range(0, len(words), 12)]
    return "\n".join(lines) + "\n"


def _deflate(data: bytes) -> bytes:
    packer = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
    return packer.compress(data) + packer.flush()


@pytest.fixture
def fake_ae8(monkeypatch, tmp_path):
    """A published file that holds two stand-in maps, and the server that
    sends its bytes; returns ``(the two texts, the requests seen, the server's settings)``."""
    texts = {"ae8min": _table_text().encode(), "ae8max": _table_text().encode() + b"\n"}
    package, ranges = b"PK the rest of the package", {}
    for key, text in texts.items():
        packed = _deflate(text)
        ranges[key] = (len(package), len(packed))
        package += packed + b"more of the package"
        monkeypatch.setitem(belts.MAPS, key, dataclasses.replace(
            belts.MAPS[key], size_bytes=len(text), sha256=hashlib.sha256(text).hexdigest()))
    # The download's prompt takes its text from the real source, when reference_data is first imported: that must
    # not happen while the stand-in is there (another test reads the prompt).
    assert reference_data.DOWNLOADS["ae8"].approx_size == f"{belts.ELECTRON_SOURCE.download_bytes / 1e3:.0f} kB"
    monkeypatch.setattr(belts, "ELECTRON_SOURCE", dataclasses.replace(belts.ELECTRON_SOURCE, ranges=ranges))
    monkeypatch.setattr(belts, "DEFAULT_DIR", tmp_path / "ae8")
    seen, server = [], {"package": package, "status": 206}

    def open_url(url, purpose, *, timeout_s, headers=None):
        seen.append((url, purpose, headers["Range"]))
        if server["status"] == 404:
            raise urllib.error.URLError("not found")
        first, last = (int(part) for part in headers["Range"].removeprefix("bytes=").split("-"))
        body = server["package"][first:last + 1] if server["status"] == 206 else server["package"]
        return contextlib.nullcontext(_Response(body, server["status"]))

    monkeypatch.setattr(network, "open_url", open_url)
    return texts, seen, server


class _Response(io.BytesIO):
    def __init__(self, data: bytes, status: int) -> None:
        super().__init__(data)
        self.status = status


def test_electrons_are_missing_until_they_are_installed():
    """Without AE8, protons work, and asking for electrons says that they
    are missing and how to get them."""
    assert belts.available("proton") and not belts.available("electron")
    with pytest.raises(belts.RadiationDataError, match="Electrons are missing.*radiation-maps --fetch"):
        belts.load("ae8max")


def test_fetch_takes_only_the_two_data_files(fake_ae8):
    """The download asks for the bytes of the two maps and nothing else of
    the package, checks them and installs them; the maps then read."""
    texts, seen, _server = fake_ae8
    found = belts.fetch()
    source = belts.ELECTRON_SOURCE
    assert seen == [(source.url, "ae8", f"bytes={first}-{first + length - 1}")
                    for first, length in source.ranges.values()]
    assert found.source == source.url and belts.installed() == found and belts.available("electron")
    assert sorted(path.name for path in belts.DEFAULT_DIR.iterdir()) == ["ae8max.asc", "ae8min.asc", "manifest.json"]
    assert (belts.DEFAULT_DIR / "ae8min.asc").read_bytes() == texts["ae8min"]
    same = belts.load("ap8max").flux([1.2, 3.0], [1.5, 2.5], [1.0, 30.0])
    assert belts.load("ae8max").flux([1.2, 3.0], [1.5, 2.5], [1.0, 30.0]) == pytest.approx(same)


@pytest.mark.parametrize("change, message", [
    ({"status": 200}, "did not send only the data file"),
    ({"status": 404}, "could not fetch AE8 MIN"),
    ({"package": b"\xff" * 200_000}, "the download is damaged"),
    ({"package": _deflate(b"0" * 40) * 5000}, "is not NASA's AE8 MIN|the download is damaged"),
])
def test_a_wrong_download_installs_nothing(fake_ae8, change, message):
    """The whole package in place of the part, no answer, damaged bytes, or
    another file: an error, and nothing is installed."""
    fake_ae8[2].update(change)
    with pytest.raises(belts.RadiationDataError, match=message):
        belts.fetch()
    assert belts.installed() is None
    assert not belts.DEFAULT_DIR.exists() or not list(belts.DEFAULT_DIR.iterdir())


def test_import_from_disk(fake_ae8, tmp_path):
    """Both files of NASA's package, from disk; one alone, another name or
    changed bytes are refused. A file changed after its installation is not read."""
    texts = fake_ae8[0]
    folder = tmp_path / "usb"
    folder.mkdir()
    files = []
    for key, text in texts.items():
        files.append(folder / f"{key}.asc")
        files[-1].write_bytes(text)
    with pytest.raises(belts.RadiationDataError, match="choose both files"):
        belts.import_files(files[:1])
    with pytest.raises(belts.RadiationDataError, match="is not an AE8 map"):
        belts.import_files([folder / "ap8max.txt"])
    with pytest.raises(belts.RadiationDataError, match="could not read"):
        belts.import_files([tmp_path / "ae8min.asc"])
    changed = files[0].read_bytes()
    files[0].write_bytes(changed[:-2] + b"9\n")
    with pytest.raises(belts.RadiationDataError, match="is not NASA's AE8 MIN"):
        belts.import_files(files)
    files[0].write_bytes(changed)
    assert belts.import_files(files).source == str(folder)
    (belts.DEFAULT_DIR / "ae8min.asc").write_bytes(changed[:-2] + b"9\n")
    with pytest.raises(belts.RadiationDataError, match="install it again"):
        belts.load("ae8min")


def test_the_command_shows_the_licence_before_it_downloads(fake_ae8, monkeypatch, capsys):
    """``radiation-maps --fetch`` names the source and the licence first.
    With no one to answer, or a No, nothing is downloaded; a Yes or
    ``--accept-licence`` downloads. Without the maps the status is still 0."""
    import sys

    from spacemissionstudio import cli

    _texts, seen, _server = fake_ae8
    assert cli.main(["radiation-maps"]) == 0
    printed = capsys.readouterr().out
    assert "ap8min.txt: ok" in printed and "ae8min.asc: not downloaded" in printed and "Electrons are missing" in printed
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert cli.main(["radiation-maps", "--fetch"]) == 1
    printed = capsys.readouterr()
    assert "NASA Open Source Agreement 1.3" in printed.out and "--accept-licence" in printed.err
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    for answer, status in (("n", 1), ("yes", 0)):
        monkeypatch.setattr("builtins.input", lambda _prompt, answer=answer: answer)
        assert cli.main(["radiation-maps", "--fetch"]) == status
        assert len(seen) == (0 if status else 2)
    assert "ae8min.asc: ok" in capsys.readouterr().out
    assert cli.main(["radiation-maps", "--fetch", "--accept-licence"]) == 0
    assert cli.main(["radiation-maps", "--import", "ae8min.txt", "nothing"]) == 1


def test_the_reference_data_lists_the_maps(fake_ae8):
    """Reference Data: the proton maps are there, the electron maps are
    optional and need no attention until they are installed."""
    from spacemissionstudio.engine import reference_data

    files = {file.name: file for file in reference_data.belt_files()}
    assert files["ap8max.txt"].status == "ok" and files["ae8max.asc"].status == reference_data.NOT_DOWNLOADED
    assert not reference_data.needs_attention(files["ae8max.asc"])
    belts.fetch()
    assert {file.status for file in reference_data.belt_files()} == {"ok"}
    text = reference_data.DOWNLOADS["ae8"].licence + reference_data.DOWNLOADS["ae8"].source
    assert "NOSA-1.3" in text and "https://pypi.org/project/radbelt/0.1.8/" in text


def test_the_published_ae8_when_it_is_installed(real_ae8):
    """The real AE8, on a computer that has it: electrons above 1 MeV at the
    equator of the outer belt's peak (L = 4 to 5) are millions per cm^2 and
    second, and solar maximum has more of them than minimum in the inner belt."""
    low, high = belts.load("ae8min"), belts.load("ae8max")
    assert (high.energies_mev[0], high.energies_mev[-1]) == (0.04, 7.0)
    assert 1e6 < high.flux([1.0], [4.5], [1.0])[0, 0] < 1e7
    assert high.flux([1.0], [1.5], [0.5])[0, 0] > low.flux([1.0], [1.5], [0.5])[0, 0]
