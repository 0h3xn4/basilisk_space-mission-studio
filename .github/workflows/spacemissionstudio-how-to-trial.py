"""For the trial of the how-to on Windows (spacemissionstudio-how-to-trial.yml): an instance, a run of 1.2 hours with a
command from Yamcs in it, the values in the archive of Yamcs, and the run again with the record of the command."""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(os.environ["GITHUB_WORKSPACE"]) / "SpaceMissionStudio" / "cpp" / "tests"))

from yamcs_server import YamcsApi  # noqa: E402

APP = [os.environ["SMS_PYTHON"], "-I", "-m", "spacemissionstudio.cli"]
yamcs = YamcsApi()
yamcs.new_instance("run1", "sms-sat-1")
run = subprocess.Popen([*APP, "run", "mission.json", "--out-dir", "out", "--ground-link", "tcp:10015", "--ground-commands"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
yamcs.wait(lambda: yamcs.packet_count("run1") > 0, 120.0, "no packet came")
sent = yamcs.post("/processors/run1/realtime/commands/sat-1/SET_WHEEL_AVAILABLE", {"args": {"WHEEL": "WHEEL_1", "AVAILABLE": "NO"}})
said = run.communicate(timeout=900)[0]
print(said[-3000:])
assert run.returncode == 0
packets = int(re.search(r"(\d+) packets sent, 0 not sent", said).group(1))
yamcs.wait(lambda: yamcs.packet_count("run1") >= packets, 60.0, f"{packets} packets were sent")
time.sleep(1.0)
rows = yamcs.history("run1", "/sat-1/ORBIT_AND_ATTITUDE__position_0")
table = Path("out/sat-1.position_N.csv").read_text().splitlines()
last = float(table[-1].split(",")[1])
print("packets", packets, "in the archive", yamcs.packet_count("run1"), "| values", len(rows), "| last value", rows[-1][1], last)
assert abs(rows[-1][1] - last) <= 1e-8 * abs(last)
print("answers:", [value for _, value in yamcs.history("run1", "/sat-1/COMMAND_ANSWER__refused_because")],
      "| acknowledgement:", yamcs.acknowledgements("run1", sent))
record = Path("out/ground_commands_sat-1.txt")
print("record:", record.read_text())
assert record.read_text().strip()
again = subprocess.run([*APP, "run", "mission.json", "--out-dir", "again", "--repeat-commands", str(record)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
print(again.stdout[-800:], again.stderr[-800:])
assert again.returncode == 0
tables = sorted(Path("out").glob("*.csv"))
differ = [table.name for table in tables if [x for x in table.read_text().splitlines() if x[:1] != "#"]
          != [x for x in (Path("again") / table.name).read_text().splitlines() if x[:1] != "#"]]
print(f"{len(tables)} tables, different in the repeat: {differ}")
assert tables and not differ
