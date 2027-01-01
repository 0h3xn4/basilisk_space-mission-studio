# Connect a run to NASA cFS

Put the flight software of a simulated spacecraft on the Software Bus of
[NASA cFS](https://github.com/nasa/cFS) (core Flight System). The apps of
your cFS then get its messages, and they can command it.

- [Build the cFS](#build-the-cfs)
- [Run a scenario with it](#run-a-scenario-with-it)
- [Command the flight software](#command-the-flight-software)
- [The same from the command line](#the-same-from-the-command-line)
- [Use the messages in an app of your own](#use-the-messages-in-an-app-of-your-own)
- [See the messages in a ground tool](#see-the-messages-in-a-ground-tool)
- [Change what goes to cFS](#change-what-goes-to-cfs)
- [Make a scenario of your own for cFS](#make-a-scenario-of-your-own-for-cfs)
- [Fly a plan from cFS](#fly-a-plan-from-cfs)
- [Let cFS decide the mode changes](#let-cfs-decide-the-mode-changes)
- [Repeat a run without cFS](#repeat-a-run-without-cfs)
- [Command a program of your own](#command-a-program-of-your-own)
- [If it does not work](#if-it-does-not-work)

## Before you start

- Linux, with SpaceMissionStudio from its installer. The link is a part in
  C++ that a source install does not have.
- The reference data. A new installation does not have all of it. On the
  first start, **Home** shows the card **Fetch or update reference data?**.
  Leave **Support data** and **Space weather** ticked, then click
  **Fetch now**.
- The tools that build cFS: Git, CMake, Make and GCC. On Debian and Ubuntu:
  `sudo apt install git cmake build-essential`.
- **Close UDP port 1234 in the firewall, or use a computer without a
  network.** The cFS of the sample mission takes commands from each network
  of the computer, and it asks for no password.

SpaceMissionStudio does not contain, change or start cFS. You get it from
NASA, with its own licence. NASA does not endorse this app. The link is for
simulation. It is not flight software.

On Windows, cFS needs WSL. We did not test that.

No person has tried this guide yet. Automatic tests run its steps on Linux
with the real cFS. If a step is not clear,
[tell us with a form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose).

## Build the cFS

You do this once.

1. Get cFS. This commit is the one that the app was tested with:

   <!-- how-to: get -->
   ```bash
   git clone https://github.com/nasa/cFS.git
   cd cFS
   git checkout 015aaa342a14c4737b507d67cc16f94dc2cf5f68
   git submodule update --init --recursive
   ```

2. Change its schedule, in the same folder. CI_LAB is the app of cFS that
   takes the messages. With this change it looks for them each 10 ms, not
   each 500 ms. All other apps keep their rate:

   <!-- how-to: schedule -->
   ```bash
   sed -i -E -e 's/(\.TickRate = )10,/\1100,/' -e 's/(\{CFE_SB_MSGID_WRAP_VALUE\(\w+\), *)([0-9]+)/\1\20/' -e '/^ *\.Config   = \{/a\        {CFE_SB_MSGID_WRAP_VALUE(CI_LAB_READ_UPLINK_MID), 1, 0},' sample_defs/tables/sch_lab_table.c
   ```

   Do this once only. To start again, type
   `git checkout sample_defs/tables/sch_lab_table.c`.

3. Build it. This takes a few minutes:

   <!-- how-to: build -->
   ```bash
   make native_std.prep
   make native_std.install
   ```

4. Start it. It stays in the terminal until you press `Ctrl+C`:

   <!-- how-to: start -->
   ```bash
   cd build-native_std/exe/cpu1
   ./core-cpu1
   ```

   You should see "CFE_ES_Main entering OPERATIONAL state". When cFS stops
   at once with an error about a queue, type
   `sudo sysctl -w fs.mqueue.msg_max=1000` and start it again.

## Run a scenario with it

1. Open the template **56 - Flight software modes for NASA cFS** in the app.
2. Click **Run** on the navigation rail. Below **NASA cFS**, tick **Connect
   the run to cFS**.
3. Click **Test the connection**.
   You should see "Connected" with the version of cFE, the number of apps
   and the time of an answer. With the change of the schedule, this time is
   about 10 ms.
4. Click **Run** in the app.
   You should see "Connected" below **cFS in this run**, and the number of
   messages grows.
5. Click **Messages**, then a row. The table below shows the values of the
   last message of this kind.

**The run takes as long as its simulated time**, here 15 minutes. **Cancel
run** ends it earlier and keeps what it computed. The clock of cFS shows
the time of the scenario, 2030-01-01.

After the run, **Results › cFS** shows what the link did. The results of the
run are the same as without cFS, bit for bit, until a command changes them.

## Command the flight software

1. During the run, click **Commands**, then **Send a command...**.
   The button is off until cFS is connected and the run has started.
2. Set **Command** to `SET_MODE` and **Mode** to `charge`. The window shows
   the octets that go to cFS.
3. Click **Send**.
   You should see "SET_MODE: accepted." The command is in the table, with
   the time of the step that took it. The satellite turns its solar cells to
   the Sun.

The command goes the same way as one from an app of cFS: to CI_LAB, over the
Software Bus, and back to the run. **Events** shows the events of all apps.

A command comes at real time, so the next run with cFS can get it at another
step. To see the same run again, [repeat it](#repeat-a-run-without-cfs).

[The commands from cFS](../models/cfs.md#the-commands-from-cfs) lists the
commands.

## The same from the command line

`mission.json` is your scenario. In the app, **File › Save as...** writes
this file. The cFS runs in another terminal.

1. Test the connection:

   <!-- how-to: status -->
   ```bash
   spacemissionstudio cfs status
   ```

2. List the messages, the commands and the numbers of the modes, wheels,
   devices and parameters:

   <!-- how-to: describe -->
   ```bash
   spacemissionstudio cfs describe mission.json
   ```

3. Run the scenario:

   <!-- how-to: run -->
   ```bash
   spacemissionstudio run mission.json --out-dir out --cfs 127.0.0.1:1234:2234
   ```

4. While it runs, send a command in one more terminal. Here the flight
   software changes to its mode 1:

   <!-- how-to: send -->
   ```bash
   spacemissionstudio cfs send SET_MODE 1
   ```

At its end the run prints how many commands it accepted. To end it earlier,
press `Ctrl+C`. It then writes no results. The messages up to there stay in
`out`, and you can [repeat them](#repeat-a-run-without-cfs).
[Use the command line](command-line.md#a-run-on-the-software-bus-of-cfs)
has all the options.

## Use the messages in an app of your own

1. On **Run › Run**, click **Write files for cFS...** and choose an empty
   folder.
   You should see "They fit this scenario." below the button.
2. Click **Open folder**. `README.txt` has the steps, and the table shows
   the files that an app needs.
3. Copy the two headers of the folder `inc` into `sample_defs/inc` of your
   cFS. Build it again.

| File | What it is |
|---|---|
| `inc/sms_msgids.h` | The message IDs, the function codes and the numbers of the modes, wheels, devices and parameters |
| `inc/sms_msgs.h` | Each message and command as a C structure |
| `commands.csv`, `parameters.csv` | The commands with their ranges, and the parameters with their values |
| `SOURCES.md` | The field of the scenario behind each entry |

An app subscribes to a message with `CFE_SB_Subscribe` and the ID from
`sms_msgids.h`. It sends a command to the run as it sends one to another
app.

## See the messages in a ground tool

TO_LAB sends the messages to one program only, the run. So the run can send
a copy to your ground tool.

1. On **Run › Run**, tick **Send a copy of each message to port** and set
   the port of the ground tool.
2. Load `sms_cfs.xtce.xml` in the ground tool. It is one of the files for
   cFS, and it describes the messages in XTCE 1.2.

The copy goes to this computer only, over UDP.

## Change what goes to cFS

**Scenario › NASA cFS** has the values that belong to the scenario:

- How often the messages go, and which do not go.
- The message IDs, when your mission uses those of the app for other things.
- The time settings of your cFS, when they are not those of the sample
  mission.

Click **List the messages** to choose them by name. Click **Apply**, then
write the files again. This changes no result of a run, except when cFS
decides the mode changes ([below](#let-cfs-decide-the-mode-changes)).

## Make a scenario of your own for cFS

Template 56 has nothing that you cannot make in a new scenario. No value
needs the JSON view.

1. Click **File › New scenario**. On **Scenario › General**, set
   **Simulation mode** to **Full attitude**.
2. On **Scenario › Spacecraft**, click **Choose a satellite...** and take
   one of the [gallery](satellite-gallery.md). That of template 56 is a
   version of **Sun observatory without wings**. Or click **Add** and give
   the spacecraft its devices yourself, in **Sensors and actuators**.
3. Open the spacecraft. In **Attitude**, set **FSW mode**, for example to
   **Orbit-frame (nadir) pointing**. This gives the spacecraft its flight
   software.
4. For changes of mode, open **Software › Modules and modes**. Add the
   further pointing modes, then the changes, and click **Apply**. A change
   at a battery level needs a **Power budget**, in the **Power** section of
   the spacecraft. That needs the Sun: tick it in **Third-body perturbers**
   on **Scenario › Environment**.
5. On **Scenario › NASA cFS**, click **List the messages**. The table then
   offers each message of your flight software. Click **Apply**.
6. On **Scenario › Environment**, set two values:
   - **Duration**: a run with cFS takes as long as its simulated time. The
     field takes a unit, so you can type `15 min`.
   - **Dynamics task rate**: 0.1 s. A new scenario has 10 s, and a message
     goes once in a step at most.
7. Run it [as above](#run-a-scenario-with-it).

## Fly a plan from cFS

The app SC (Stored Command) of cFS holds commands with a time, and sends each
one when its time comes. It can fly the commands of an
[operations plan](operations.md).

1. Make the plan on **Analyses › Plan**.
2. On **Run › Run**, below **NASA cFS**, tick **With the commands of the
   plan**. Click **Write files for cFS...** and choose a folder.
   `SOURCES.md` lists each command, and what cFS cannot do with the reason.
3. Copy the tables into your cFS and build it again. `FOLDER` is the folder
   of step 2:

   ```bash
   cp FOLDER/tables/*.c sample_defs/tables/
   make native_std.install
   ```

4. Start `core-cpu1`. Tick **Connect the run to cFS** and **Start them with
   the run**, then click **Run** in the app.
   You should see "ATS A Execution Started" in **Events**, and each command
   in **Commands** at its time.

To start the plan later, leave the second tick out. Click **Commands**, then
**Start the plan** during the run. SC leaves out the commands whose time is
past.

From the command line, `spacemissionstudio plan schedule mission.json
--plan-out plan.json` makes the plan. `cfs files mission.json --out FOLDER --plan
plan.json` writes the files, and `run ... --cfs-plan` starts it.

## Let cFS decide the mode changes

The app LC (Limit Checker) of cFS can look at the
[mode changes](../models/flight-software-and-navigation.md#the-pointing-modes) of the scenario in place of the
app. Template 56 has two.

1. On **Scenario › NASA cFS**, set **Decided by** to **cFS** and click
   **Apply**.
   When "Not applied" says that the changes need more relative sequences,
   it also says which setting of your cFS gives more.
2. Click **Write files for cFS...** on **Run › Run**. Copy the tables and
   build cFS again, as in step 3 above.
3. Start `core-cpu1` and run the scenario with cFS.
   You should see the events of LC and SC in **Events**. **Mode changes** has
   three times for each change: that of the app, that of LC and that of the
   command.

A run of this scenario now needs cFS. Set **Decided by** back to **The app**
to run it alone.

## Repeat a run without cFS

Each run writes the messages of cFS to a file. A repeat takes them from
there. It needs no cFS, and it is faster than real time.

1. Open **Results › cFS** of a run, and click **Repeat without cFS**.
   **Run › Run** says which run comes again.
2. Click **Run**.
   You should see **Repeated** on **Results › cFS**, with the same commands
   and events. The results are the same, bit for bit.
3. To stop this, click **Do not repeat it** on **Run › Run**.

You can change a value of the scenario before the repeat. cFS does not see
the change, so its commands stay those of the first run. **Open folder** has the
files. The app keeps those of the last 10 runs.

From the command line, `run` writes them into the folder of `--out-dir`:

```bash
spacemissionstudio run mission.json --out-dir out2 --repeat-commands out/cfs_messages.txt
```

## Command a program of your own

Your own flight software program can be the one that cFS commands. First
[fly it in the loop](flight-software-and-sil.md#fly-the-flight-software-in-the-loop)
without cFS.

1. On **Run › Run**, choose the mode **SIL** and your program.
2. Tick **Connect the run to cFS**, and click **Run** in the app.
3. Click **Commands**, then **Send a command...**. The commands that your
   program declares are in the list, with "(of the program)".
4. Set the numbers and click **Send**.
   You should see the answer of your program, "accepted" or "refused: by the
   program". Its events are in the table **Events**.

From the command line, type
`spacemissionstudio sil mission.json --spacecraft sat-1 --binary prog --cfs 127.0.0.1:1234:2234`.
`cfs describe mission.json --sil prog` lists the function codes, and
`cfs send 32 0.002` sends the first command of the program.

## If it does not work

| What you see | What to do |
|---|---|
| **Connect the run to cFS** is grey | This installation has no link. Use an installer for Linux or Windows |
| "cFS does not answer" | Start `core-cpu1` first. Compare the ports with those of CI_LAB and TO_LAB in your mission |
| The connection is slow | The schedule table does not have the change of step 2, or cFS was not built after it |
| The port is in use | Another program has the port of TO_LAB, for example a second run or a ground tool. Close it |
| The system refuses the port | No program has to be there. Windows keeps some ports for itself: `netsh int ipv4 show excludedportrange protocol=udp` lists them. Give cFS and the app another port |
| "No answer" during a run | cFS stopped, or it is busy. The run goes on without it. Start cFS again before the next run |
| The time of cFS is 10 ms or more from that of the run | The computer had too much to do, and cFS lost a tick of its clock. Close other programs |
| "cFS cannot load the stored commands of the plan" | Its build does not have the tables of the plan. Copy them and build it again |
| "cFS did not find ... mode change(s) of the scenario" | Its tables are from an older scenario. Write the files again, copy them and build it |
| "the record ... does not fit this scenario" | The scenario has other wheels, modes or parameters than the run of the record. Open the scenario of that run, or run with cFS again |
| A command is refused | The table **Commands** gives the reason |
| A command has no answer | Look at **Events**. CI_LAB drops a message that it cannot read |

[cFS on the Software Bus](../models/cfs.md) has the exact definition of the
messages, the time and the errors.

---

**Next:** [See a run in a ground tool](ground-link.md) ·
[How-to guides](README.md)
