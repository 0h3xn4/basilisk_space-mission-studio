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

"""Space weather in a package that ships no data files (owner decision
Q-02, audit 2026-12): the wheel and the installers leave out CelesTrak's
SW-All.txt and NASA MSFC's prediction table, whose redistribution rights
are not clear. Without them a run says how to fetch the data instead of
failing obscurely, and never falls back silently to another forecast; the
fetch gets MSFC's current table too."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from spacemissionstudio.engine import reference_data, spaceweather

_SHIPPED_MSFC = spaceweather.MSFC_BUNDLED_PATH  # the source checkout's copy


@pytest.fixture
def no_shipped_files(monkeypatch, tmp_path):
    """As in an installed package: neither file next to the code."""
    monkeypatch.setattr(spaceweather, "BUNDLED_DATA_PATH", tmp_path / "absent" / "SW-All.txt")
    monkeypatch.setattr(spaceweather, "MSFC_BUNDLED_PATH", tmp_path / "absent" / "dec2026f10-prd.txt")


@pytest.fixture
def no_shipped_msfc(monkeypatch, tmp_path):
    monkeypatch.setattr(spaceweather, "MSFC_BUNDLED_PATH", tmp_path / "absent" / "dec2026f10-prd.txt")


def test_without_any_data_a_run_says_how_to_fetch_it(no_shipped_files):
    """With no space-weather file installed, a run says how to fetch one (Q-02)."""
    with pytest.raises(spaceweather.SpaceWeatherError, match="no space-weather data is installed.*Fetch or update"):
        spaceweather.real_data_path("bundled")


def test_a_fetched_file_is_used_when_none_is_shipped(no_shipped_files, monkeypatch, tmp_path):
    """A fetched space-weather file is used when the package ships none (Q-02)."""
    fetched = tmp_path / "SW-All.csv"
    fetched.write_text("fetched", encoding="utf-8")
    monkeypatch.setattr(spaceweather, "cached_fetch_path", lambda dataset, cache_dir=None: fetched)
    monkeypatch.setattr(spaceweather, "load_celestrak", lambda path: type("D", (), {"last_observed": None})())
    assert spaceweather.real_data_path("bundled") == fetched


def test_without_an_msfc_table_a_run_past_the_forecast_is_refused(no_shipped_msfc):
    """Before Q-02 the shipped table always existed. Without it, the days
    past CelesTrak's forecast would come from NOAA's monthly F10.7 instead
    of the MSFC prediction ESA AD10 prescribes: refused, with the fix."""
    with pytest.raises(spaceweather.SpaceWeatherError, match="no NASA MSFC prediction is installed"):
        spaceweather.resolve("bundled", datetime(2030, 1, 1, tzinfo=UTC), datetime(2030, 1, 2, tzinfo=UTC))


def test_without_an_msfc_table_a_run_in_the_observations_still_runs(no_shipped_msfc):
    """Without the MSFC table, a run inside the observed days still runs (Q-02)."""
    resolved = spaceweather.resolve("bundled", datetime(2020, 6, 1, tzinfo=UTC), datetime(2020, 6, 2, tzinfo=UTC))
    assert resolved.forecast_file is None and resolved.path.is_file()


def _fake_downloads(monkeypatch, table: bytes, issue: str = "dec2026f10-prd"):
    page = (f'<a href="https://www.nasa.gov/wp-content/uploads/2026/12/{issue}-plt.png">plot</a>'
            f'<a href="https://www.nasa.gov/wp-content/uploads/2026/12/{issue}.txt?emrc=79c945">Table 3</a>'
            f'<a href="https://www.nasa.gov/wp-content/uploads/2026/12/{issue}75.txt">other</a>').encode()
    asked = []

    def download(url, timeout_s):
        asked.append(url)
        return page if url == spaceweather.MSFC_PAGE_URL else table

    monkeypatch.setattr(spaceweather, "_download", download)
    return asked


def test_fetch_msfc_installs_the_table_the_page_links(no_shipped_msfc, monkeypatch, tmp_path):
    """The page's link to the current ``*f10-prd.txt`` is followed; the
    table must parse; it is then what runs use; an older issue goes."""
    cache = tmp_path / "cache"
    (cache / "msfc").mkdir(parents=True)
    (cache / "msfc" / "nov2026f10-prd.txt").write_bytes(_SHIPPED_MSFC.read_bytes())
    asked = _fake_downloads(monkeypatch, _SHIPPED_MSFC.read_bytes())
    path = spaceweather.fetch_msfc(cache, force=True)
    assert asked == [spaceweather.MSFC_PAGE_URL, "https://www.nasa.gov/wp-content/uploads/2026/12/dec2026f10-prd.txt"]
    assert path == cache / "msfc" / "dec2026f10-prd.txt" and path.read_bytes() == _SHIPPED_MSFC.read_bytes()
    assert sorted(p.name for p in (cache / "msfc").iterdir()) == ["dec2026f10-prd.txt",
                                                                  "dec2026f10-prd.txt.manifest.json"]
    assert spaceweather.installed_msfc_path(cache) == path
    resolved = spaceweather.resolve("bundled", datetime(2030, 1, 1, tzinfo=UTC), datetime(2030, 1, 2, tzinfo=UTC),
                                    cache_dir=cache)
    assert resolved.forecast_file == path


def test_fetch_msfc_refuses_a_file_that_is_not_a_prediction_table(no_shipped_msfc, monkeypatch, tmp_path):
    """fetch_msfc refuses a download that is not an MSFC prediction table (Q-02)."""
    _fake_downloads(monkeypatch, b"<html>moved</html>")
    with pytest.raises(spaceweather.SpaceWeatherError, match="not a usable MSFC prediction table"):
        spaceweather.fetch_msfc(tmp_path, force=True)
    assert spaceweather.cached_msfc_path(tmp_path) is None


def test_the_space_weather_fetch_also_gets_msfc_when_none_is_shipped(no_shipped_msfc, monkeypatch, tmp_path):
    """The one fetch the start-up card and the Reference data window make
    (``fetch("SW-All")``) brings both files."""
    calls = []

    class Response:
        def read(self, n=-1):
            return b"DATE,BSRN\n"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(spaceweather.network, "open_url", lambda url, purpose, **kwargs: Response())
    monkeypatch.setattr(spaceweather, "_install", lambda dest, data, url: dest)
    monkeypatch.setattr(spaceweather, "fetch_msfc", lambda cache_dir=None, force=False, timeout_s=30.0:
                        calls.append((cache_dir, force)))
    spaceweather.fetch("SW-All", cache_dir=tmp_path, force=True)
    assert calls == [(tmp_path, True)]



def test_a_failed_msfc_fetch_says_the_space_weather_file_is_installed(no_shipped_msfc, monkeypatch, tmp_path):
    """NASA's site can refuse a download (HTTP 429) while CelesTrak's
    succeeds; the error then says that the space weather file is in place
    and only the MSFC prediction is missing."""

    class Response:
        def read(self, n=-1):
            return b"DATE,BSRN\n"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def refuse(cache_dir=None, force=False, timeout_s=30.0):
        raise spaceweather.SpaceWeatherError("could not fetch https://www.nasa.gov/: HTTP Error 429")

    monkeypatch.setattr(spaceweather.network, "open_url", lambda url, purpose, **kwargs: Response())
    monkeypatch.setattr(spaceweather, "_install", lambda dest, data, url: dest)
    monkeypatch.setattr(spaceweather, "fetch_msfc", refuse)
    with pytest.raises(spaceweather.SpaceWeatherError, match=r"SW-All is installed .* MSFC prediction could not be fetched.*429"):
        spaceweather.fetch("SW-All", cache_dir=tmp_path, force=True)

def test_with_the_shipped_table_the_fetch_leaves_msfc_alone(monkeypatch, tmp_path):
    """A source checkout keeps its table: nothing about MSFC is fetched."""
    calls = []

    class Response:
        def read(self, n=-1):
            return b"DATE,BSRN\n"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(spaceweather.network, "open_url", lambda url, purpose, **kwargs: Response())
    monkeypatch.setattr(spaceweather, "_install", lambda dest, data, url: dest)
    monkeypatch.setattr(spaceweather, "fetch_msfc", lambda *a, **k: calls.append(a))
    spaceweather.fetch("SW-All", cache_dir=tmp_path, force=True)
    assert calls == []


def test_the_reference_data_list_shows_both_files_as_missing(no_shipped_files):
    """The reference-data list shows both space-weather files as missing when none is installed (Q-02)."""
    files = reference_data._space_weather_files(datetime(2026, 12, 13, tzinfo=UTC).date())
    states = {(f.kind, f.status) for f in files}
    assert ("space weather", "missing") in states and ("solar-activity prediction", "missing") in states
    assert all("Fetch or update" in f.note for f in files if f.status == "missing")


def test_the_packages_leave_both_files_out():
    """pyproject.toml lists neither file as package data and excludes both
    by name; MANIFEST.in keeps them out of the sdist."""
    root = Path(__file__).resolve().parents[1]
    import tomllib

    setuptools = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
    names = ("data/spaceweather/SW-All.txt", "data/spaceweather/dec2026f10-prd.txt")
    assert not set(names) & set(setuptools["package-data"]["spacemissionstudio"])
    assert set(names) <= set(setuptools["exclude-package-data"]["spacemissionstudio"])
    manifest = (root / "MANIFEST.in").read_text(encoding="utf-8")
    assert all(f"exclude spacemissionstudio/{name}" in manifest for name in names)


def test_celestraks_text_file_can_be_imported_too(no_shipped_files, tmp_path):
    """E2E-17: CelesTrak gives SW-All as .csv and as .txt. An imported .txt
    is kept as SW-All.csv, and was then read as a CSV and refused."""
    shipped = Path(spaceweather.__file__).resolve().parents[1] / "data" / "spaceweather" / "SW-All.txt"
    if not shipped.exists():
        pytest.skip("the source checkout's CelesTrak file is not here")
    installed = spaceweather.import_file(shipped, cache_dir=tmp_path)
    assert installed == tmp_path / "SW-All.csv"
    assert spaceweather.load_celestrak(installed).last_observed == spaceweather.load_celestrak(shipped).last_observed


def test_a_data_file_that_cannot_be_read_is_named(no_shipped_files, tmp_path):
    """E2E-17: a damaged file was reported as no file at all."""
    (tmp_path / "SW-All.csv").write_text("damaged", encoding="utf-8")
    with pytest.raises(spaceweather.SpaceWeatherMissing, match="SW-All.csv cannot be read.*Fetch or update"):
        spaceweather.real_data_path("bundled", cache_dir=tmp_path)
