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

"""A Yamcs server for the tests, started with the folder that the app's
writer made, and asked through its HTTP API. No code of Yamcs is here:
``SMS_YAMCS`` names its unpacked package."""

import json
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ADDRESS, PORT = "127.0.0.1", 8090
FIRST, LAST = "1900-01-01T00:00:00Z", "2200-01-01T00:00:00Z"  # the whole archive
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # this computer only


class YamcsApi:
    """The HTTP API of a Yamcs that runs on this computer."""

    def alive(self) -> bool:
        return True

    def log(self) -> str:
        return ""

    def wait(self, ready, timeout_s: float, message: str) -> None:
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            try:
                if ready():
                    return
            except OSError:
                pass
            assert self.alive(), f"Yamcs has ended:\n{self.log()}"
            time.sleep(0.2)
        raise AssertionError(f"{message}\n{self.log()}")

    def _call(self, path: str, data: bytes | None = None) -> dict:
        request = urllib.request.Request(f"http://{ADDRESS}:{PORT}/api{path}", data, {"Content-Type": "application/json"})
        try:
            with _local.open(request, timeout=30) as answer:
                return json.loads(answer.read() or b"{}")
        except urllib.error.HTTPError as error:
            raise OSError(f"{path}: {error.code} {error.read().decode(errors='replace')[:400]}") from error

    def get(self, path: str, **query) -> dict:
        return self._call(path + ("?" + urllib.parse.urlencode(query) if query else ""))

    def post(self, path: str, body: dict | None = None) -> dict:
        return self._call(path, json.dumps(body or {}).encode())

    def new_instance(self, name: str, template: str) -> None:
        """As Create instance does in the browser: a template and a name."""
        state = self.post("/instances", {"name": name, "template": template})["state"]
        assert state == "RUNNING", f"the instance {name} is {state}\n{self.log()}"

    def packet_count(self, name: str) -> int:
        rows = self.post(f"/archive/{name}:executeSql", {"statement": "select count(*) from tm"})["rows"]
        return int(next(value for key, value in rows[0]["values"][0].items() if key != "type"))

    def history(self, name: str, parameter: str) -> list[tuple[str, object]]:
        """``(packet time, value)`` of a parameter, all of them."""
        found, query = [], {"start": FIRST, "stop": LAST, "order": "asc", "limit": 1000}
        while True:
            page = self.get(f"/archive/{name}/parameters{urllib.parse.quote(parameter)}", **query)
            found += [(row["generationTime"], _value(row["engValue"])) for row in page.get("parameter", [])]
            if "continuationToken" not in page:
                return found
            query["next"] = page["continuationToken"]

    def acknowledgements(self, name: str, command: dict) -> dict[str, str]:
        entry = self.get(f"/archive/{name}/commands/{command['id']}")
        return {one["name"]: one["value"].get("stringValue") for one in entry["attr"] if one["name"].endswith("_Status")}


class YamcsServer(YamcsApi):
    """The server of the package ``home`` with the configuration folder ``folder``, as next_steps.txt says."""

    def __init__(self, home: str, folder: Path, log: Path):
        with socket.socket() as probe:
            assert probe.connect_ex((ADDRESS, PORT)) != 0, f"another program answers on port {PORT}"
        self._log_path, self._log = log, log.open("w", encoding="utf-8")
        self._process = subprocess.Popen([str(Path(home) / "bin" / "yamcsd"), "--etc-dir", str(folder), "--no-color"],
                                         stdout=self._log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        try:
            self.wait(lambda: self.get("") is not None, 90.0, "the server does not answer")
        except BaseException:
            self.stop()
            raise

    def stop(self) -> None:
        self._process.terminate()
        self._process.wait(60)
        self._log.close()

    def alive(self) -> bool:
        return self._process.poll() is None

    def log(self) -> str:
        return self._log_path.read_text(encoding="utf-8", errors="replace")[-4000:]


def _value(data: dict):
    kind = data["type"]
    if kind in ("DOUBLE", "FLOAT"):
        return float(data["doubleValue" if kind == "DOUBLE" else "floatValue"])
    if kind in ("UINT64", "SINT64", "UINT32", "SINT32"):
        return int(data[f"{kind.lower()}Value"])
    return data.get("stringValue", data.get("booleanValue"))
