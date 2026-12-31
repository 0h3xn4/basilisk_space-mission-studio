# See a run in a ground tool

Send the telemetry of a run to a ground tool, for example Yamcs or
AIT-Core, and send commands to the run. The packets are CCSDS space
packets, and an XTCE file describes them. So a tool that is not on this
page can connect too.

- [See a run in Yamcs](#see-a-run-in-yamcs)
- [Send a command, and repeat the run with it](#send-a-command-and-repeat-the-run-with-it)
- [The same from the command line](#the-same-from-the-command-line)
- [Use AIT-Core](#use-ait-core)
- [Use another tool](#use-another-tool)
- [Change what the run sends](#change-what-the-run-sends)
- [If it does not work](#if-it-does-not-work)

## Before you start

- SpaceMissionStudio from an installer for Linux or Windows. The ground
  link is a part in C++ that a source install does not have.
- The reference data. A new installation does not have all of it. On the
  first start, **Home** shows the card **Fetch or update reference data?**.
  Leave **Support data** and **Space weather** ticked, then click
  **Fetch now**.
- A ground tool on the same computer. The link has no password and no
  encryption, so it uses only `127.0.0.1`.
- For Yamcs: Java 17 or later, on Linux or Windows. This page was tested
  with Yamcs 5.14.3 on both. The makers of Yamcs give a package for Linux
  only. On Windows it needs one more file from them, in step 1.

SpaceMissionStudio does not contain, change or start a ground tool. Get
each tool from its makers, with its own licence.

Nobody who is new to Yamcs has tried this guide yet. If a step is not clear,
[tell us with a form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose).

## See a run in Yamcs

1. Get Yamcs and unpack it. On Linux, type this in a terminal:

   <!-- how-to: package -->
   ```bash
   curl -fLO https://github.com/yamcs/yamcs/releases/download/yamcs-5.14.3/yamcs-5.14.3-linux-x86_64.tar.gz
   tar -xzf yamcs-5.14.3-linux-x86_64.tar.gz
   ```

   On Windows, type this in PowerShell. The last line replaces a file of
   the package with the one that also works on Windows:

   <!-- how-to: package-windows -->
   ```powershell
   curl.exe -fLO https://github.com/yamcs/yamcs/releases/download/yamcs-5.14.3/yamcs-5.14.3-linux-x86_64.tar.gz
   tar.exe -xzf yamcs-5.14.3-linux-x86_64.tar.gz
   curl.exe -fL -o yamcs-5.14.3\lib\rocksdbjni-9.4.0.12.jar https://repo1.maven.org/maven2/org/yamcs/yamcs-rocksdb/9.4.0.12/yamcs-rocksdb-9.4.0.12.jar
   ```

2. Open a scenario in the app, for example the template
   **07 - Attitude pointing with real ADCS hardware**.
3. Click **Run** on the navigation rail. Below **Ground link**, tick
   **Connect the run to a ground tool**.

   ![Run › Run with the ground link on: the transport, the port, the commands, the wait for the ground tool and the files for Yamcs; NASA cFS below](../images/ground_link.png)

4. Set **Files for** to **Yamcs**, then click **Write files...**. Choose
   an empty folder.
   You should see "They fit this scenario." below the button.
5. Click **Open folder**. The file `yamcs/next_steps.txt` has the command
   that starts Yamcs with these files, one for Linux and one for Windows.
   Type it in the folder `yamcs-5.14.3` of step 1. Leave that window open.
6. Open `http://127.0.0.1:8090` in a browser.
   You should see the page **Instances** of Yamcs.
7. Click **Create instance**. Choose the template with the name of your
   spacecraft, for example `sms-sat-1`. Give the instance a name, for
   example `run1`.
8. Click **Run** in the app.
   You should see "Connected" below **Ground link of this run**, and the
   number of packets grows.
9. Click the instance in Yamcs, then **Telemetry › Parameters**. Open the
   folder with the name of your spacecraft.
   You should see the values of the run. The clock of Yamcs shows the time
   of the simulation.

After the run, **Results › Ground Link** shows what the link sent.

Make a new instance for each run. The runs of one scenario have the same
start time, so two runs in one instance would mix. Stop the old instance
first, or both take the packets.

## Send a command, and repeat the run with it

A run without a pace is much faster than real time. To have time for a
command, slow it down.

1. On **Run › Run**, tick **Show in 3D View while running**. Set **Pace**
   to **10× real time**.
2. Below **Ground link**, tick **Take commands from the ground tool**.
3. Make a new instance in Yamcs, then click **Run** in the app.
4. Click **Run** on the navigation rail. The tables below **Ground link of
   this run** follow the link.
5. In Yamcs, click **Commanding › Send a command**. Open the folder with the
   name of your spacecraft and choose `SET_WHEEL_AVAILABLE`.
6. Set `WHEEL` to `WHEEL_1` and `AVAILABLE` to `NO`. Send the command.
   You should see the command in the table **Commands**. It has the result
   **Accepted** and the time of the step that took it.
7. Wait for the end of the run, or click **Cancel run**. Open **Results ›
   Ground Link**.
   You should see "1 command took part in" with the name of the run.
8. Click **Repeat with these commands**, then **Run**.
   The new run does the same command at the same step, without a ground
   tool. Its results are the same, bit for bit.

[The ground link](../models/ground-link.md#the-commands) lists the
commands.

## The same from the command line

`mission.json` is your scenario, with a spacecraft that has the name
`sat-1`. In the app, **File › Save as...** writes this file.
The commands are for a terminal on Linux. On Windows, use the app as above.

1. Get Yamcs as above. Write the files:

   <!-- how-to: files -->
   ```bash
   spacemissionstudio ground-link files mission.json --out link-files --tool yamcs
   ```

2. Start Yamcs. It stays in the terminal until you press `Ctrl+C`:

   <!-- how-to: server -->
   ```bash
   yamcs-5.14.3/bin/yamcsd --etc-dir "$PWD/link-files/yamcs"
   ```

3. In a second terminal, make an instance for the run:

   <!-- how-to: instance -->
   ```bash
   curl -fsS -H "Content-Type: application/json" -d '{"name": "run1", "template": "sms-sat-1"}' http://127.0.0.1:8090/api/instances
   ```

4. Run the scenario:

   <!-- how-to: run -->
   ```bash
   spacemissionstudio run mission.json --out-dir out --ground-link tcp:10015 --ground-commands
   ```

   The run waits until Yamcs is connected. Then it sends its packets. It
   writes the commands that it takes into `out/ground_commands_sat-1.txt`.

[Use the command line](command-line.md#ground-link) has all the options.

## Use AIT-Core

AIT-Core reads the telemetry over UDP. It cannot send the commands of a
run. The test used AIT-Core 3.1.2.

1. Install AIT-Core as its makers say.
2. On **Run › Run**, set **Transport** to **UDP** and **Files for** to
   **AIT-Core**. Click **Write files...** and choose an empty folder.
3. Do the steps in the file `ait/next_steps.txt` of this folder. They set
   two environment variables and start the server of AIT.
4. Click **Run** in the app.

Over UDP the run cannot see whether a packet arrived. When the ground tool
is slower than the run, packets are lost.

## Use another tool

Set **Files for** to **Another tool that reads XTCE**. The app writes a
folder for each spacecraft:

| File | What it is |
|---|---|
| `ground_link.xtce.xml` | The packets and the commands in XTCE 1.2 |
| `ground_link.txt` | The address, the packets and the commands as text |

Over TCP the run listens and the ground tool connects. Over UDP the run
sends the packets to the port. The first spacecraft has the port that you
set, and each other one has the next port.
[The ground link](../models/ground-link.md) describes each byte.

A plug-in can add the files for one more tool:
[Add your own models and rules](plugins.md).

## Change what the run sends

**Scenario › Ground link** has the interval of the packets of each
spacecraft. A packet can have an interval of its own, and you can leave out
a packet. For a SIL run it also has the names, units and ranges of the
numbers of your program's commands. Click **Apply**, then write the files
again.

This changes no result of a run.

## If it does not work

| What you see | What to do |
|---|---|
| **Connect the run to a ground tool** is grey | This installation has no ground link. Use an installer for Linux or Windows |
| "no ground tool connected to 127.0.0.1" | Start the ground tool first, and compare its port with the one on **Run › Run**. Or click **Start without it** while the run waits |
| The port is in use | Another program has the port. Close it, or choose another **Port** and write the files again |
| The files are "for an older version of the scenario" or "for other settings of the link" | Click **Write files...** again, then start the ground tool again |
| Yamcs shows no values | Look at the page **Links** of the instance. It must be the only instance that runs |
| A command is refused | The table **Commands** gives the reason and the range |

---

**Next:** [Flight software and SIL](flight-software-and-sil.md) ·
[How-to guides](README.md)
