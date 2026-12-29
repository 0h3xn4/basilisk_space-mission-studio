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
"""Starts a Yamcs server with the trial's configuration (the folder
``yamcs/``) and asks it questions through its HTTP API. The trial's
scripts use it; the app does not."""

from __future__ import annotations

import json
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CONFIGURATION = Path(__file__).resolve().parent / "yamcs"
FIRST, LAST = "1900-01-01T00:00:00Z", "2200-01-01T00:00:00Z"  # the whole archive
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 127.0.0.1 only


class Yamcs:
    """A server of the unpacked Yamcs package ``home``, with its data in
    ``work``; the data of an earlier start is deleted."""

    url = "http://127.0.0.1:8090/api"

    def __init__(self, home: Path, work: Path):
        self.home, self.work = Path(home).resolve(), Path(work).resolve()
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", 8090)) == 0:
                raise RuntimeError("another program answers on port 8090: stop it first")
        for old in ("etc", "yamcs-data"):  # an instance of an earlier start would keep its port
            shutil.rmtree(self.work / old, ignore_errors=True)
        shutil.copytree(CONFIGURATION, self.work / "etc")
        template = self.work / "etc" / "instance-templates" / "sms-run" / "template.yaml"
        template.with_name("template.yaml.jinja").rename(template)  # with its "{% if %}" lines it is no YAML file yet
        self._log = (self.work / "yamcs.log").open("w")
        self._process = subprocess.Popen(  # noqa: S603 -- the package that the user names
            [str(self.home / "bin" / "yamcsd"), "--etc-dir", str(self.work / "etc"), "--data-dir", str(self.work / "yamcs-data"),
             "--no-color"], stdout=self._log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # a stopped trial also stops its server
        try:
            self._wait(lambda: self.get("") is not None, 60.0, "the server does not answer")
        except BaseException:
            self._process.terminate()
            raise

    def __enter__(self) -> Yamcs:
        return self

    def __exit__(self, *_exc) -> None:
        self._process.terminate()
        self._process.wait(30)
        self._log.close()

    def _wait(self, ready, timeout_s: float, message: str) -> None:
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            try:
                if ready():
                    return
            except (OSError, urllib.error.HTTPError):
                pass
            time.sleep(0.2)
        raise TimeoutError(f"{message} (see {self.work / 'yamcs.log'})")

    def _call(self, path: str, data: bytes | None = None, method: str | None = None) -> dict:
        request = urllib.request.Request(self.url + path, data, {"Content-Type": "application/json"}, method=method)  # noqa: S310 -- 127.0.0.1
        try:
            with _local.open(request, timeout=30) as answer:
                return json.loads(answer.read() or b"{}")
        except urllib.error.HTTPError as exc:
            raise OSError(f"{path}: {exc.code} {exc.read().decode(errors='replace')[:300]}") from exc

    def get(self, path: str, **query) -> dict:
        return self._call(path + ("?" + urllib.parse.urlencode(query) if query else ""))

    def post(self, path: str, body: dict) -> dict:
        return self._call(path, json.dumps(body).encode())

    def new_run(self, name: str, xtce: Path, port: int = 10015, command_port: int = 10025, **options: str) -> str:
        """A new instance for one run, from the template; ``options`` are its
        other variables (``epoch``, ``leap``, ``cds``, ``tcp``)."""
        values = {"mdb": str(Path(xtce).resolve()), "tmPort": str(port), "tcPort": str(command_port), **options}
        state = self.post("/instances", {"name": name, "template": "sms-run", "templateArgs": values})["state"]
        if state != "RUNNING":
            raise RuntimeError(f"the instance {name} is {state} (see {self.work / 'yamcs.log'})")
        return name

    def end_run(self, name: str) -> None:
        """Stops the instance, so that the next one can have its port."""
        self._call(f"/instances/{name}:stop", b"")

    def sql(self, name: str, statement: str) -> list:
        rows = self.post(f"/archive/{name}:executeSql", {"statement": statement}).get("rows", [])
        return [[next((v for k, v in value.items() if k != "type"), None) for value in row["values"]] for row in rows]

    def packet_count(self, name: str) -> int:
        return int(self.sql(name, "select count(*) from tm")[0][0])

    def wait_for_packets(self, name: str, count: int, timeout_s: float = 20.0) -> int:
        """The number of packets in the archive, once it is ``count`` or does not grow for 2 s."""
        end, last, since = time.monotonic() + timeout_s, -1, time.monotonic()
        while time.monotonic() < end:
            now = self.packet_count(name)
            if now != last:
                last, since = now, time.monotonic()
            if now >= count or time.monotonic() - since > 2.0:
                break
            time.sleep(0.2)
        return last

    def packets(self, name: str, limit: int = 1000) -> list[dict]:
        """The first packets of the archive: name, time, the bytes (base64)."""
        return self.get(f"/archive/{name}/packets", start=FIRST, stop=LAST, order="asc", limit=limit).get("packets", [])

    def history(self, name: str, parameter: str, **query) -> list[tuple[str, object]]:
        """``(packet time, value)`` of a parameter (full name; the value is
        None where Yamcs could not decode it). ``stop`` must
        be in the query: Yamcs takes the computer's clock without it, and a
        scenario in the future then has no history."""
        found: list = []
        query = {"start": FIRST, "stop": LAST, "order": "asc", "limit": 1000, **query}
        while True:
            page = self.get(f"/archive/{name}/parameters{parameter}", **query)
            found += [(row["generationTime"], value(row["engValue"]) if "engValue" in row else None)
                      for row in page.get("parameter", [])]
            if "continuationToken" not in page:
                return found
            query["next"] = page["continuationToken"]


def value(data: dict):
    """The value of a Yamcs ``Value`` message."""
    kind = data["type"]
    if kind in ("DOUBLE", "FLOAT"):
        return float(data["doubleValue" if kind == "DOUBLE" else "floatValue"])
    if kind in ("UINT64", "SINT64", "UINT32", "SINT32"):
        return int(data[{"UINT64": "uint64Value", "SINT64": "sint64Value", "UINT32": "uint32Value",
                         "SINT32": "sint32Value"}[kind]])
    return data.get("stringValue", data.get("booleanValue"))
