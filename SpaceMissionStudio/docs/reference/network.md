# Network use, offline mode and telemetry

SpaceMissionStudio has **no telemetry**: no usage statistics, no crash
reports, no update check. It uses the network only for a download that
you start, and only the addresses of that download. This page tells:

- what can use the network;
- how the tool enforces the rules;
- how to stop all downloads for good;
- what is outside the control of the tool.

## Contents

- [What can reach the network](#what-can-reach-the-network)
- [Offline mode](#offline-mode)
- [How it is enforced](#how-it-is-enforced)
- [The network log](#the-network-log)
- [What this does not cover](#what-this-does-not-cover)
- [How it is tested](#how-it-is-tested)
- [Check it yourself](#check-it-yourself)

## What can reach the network

Each download is a *purpose* in `spacemissionstudio/network.py`, with the
only hosts that it can connect to. `spacemissionstudio network` prints
this list:

| Download | Hosts | Started by |
|---|---|---|
| Basilisk support data (SPICE kernels, gravity, magnetic field, albedo, atmosphere) | raw.githubusercontent.com, naif.jpl.nasa.gov, lambda.gsfc.nasa.gov, hanspeterschaub.info (Basilisk's backup) | **Download...** in the **Reference data** window, the start-up card, `kernels-status` |
| Space weather (CelesTrak; NASA MSFC's solar-cycle prediction) | celestrak.org, www.nasa.gov (only when the package has no MSFC table) | the same, and `spaceweather-download` |
| Earth orientation files | naif.jpl.nasa.gov | the same, and `earth-orientation --fetch` |
| Small-body ephemerides (433 Eros) | naif.jpl.nasa.gov | **Download...**, `small-bodies --fetch` |
| Planetary ephemeris DE440 | naif.jpl.nasa.gov | **Download...**, `ephemeris --fetch`, **Download DE440...** on Scenario › Environment |
| ITU-R P.676 tables | www.itu.int | **Download...**, `gaseous-attenuation --fetch` |
| Trapped electron maps AE8 (NASA's package on PyPI) | files.pythonhosted.org | **Download...**, **Orbit › Radiation belts › Get electron maps...**, `radiation-maps --fetch` |

All other work stays on your computer:

- a run, an export and a Monte Carlo batch;
- the plots of the GUI and the 3D model editor;
- **Results › 3D View** (the run in 3D, drawn from the images in the
  package);
- the IDM-CIC import.

You can also install each file of a download from disk
([Reference data](../user-manual/reference-data.md)).

A software-in-the-loop run connects to your program through a Unix
socket or 127.0.0.1, never through another computer. With **Telemetry to
UDP port** (off by default), it also sends its messages to ground
software on 127.0.0.1. A run with the
[ground link](../models/ground-link.md) (off by default) opens a port on
127.0.0.1 for a ground tool. For a ground tool on another computer, use a
relay of your own. A run with [cFS](../models/cfs.md) (off by default) sends
to 127.0.0.1 and has a port there. The cFS itself, which you start, listens
on each network of the computer.

## Offline mode

In offline mode, no download can start:

- **Download...** is off;
- the start-up card does not open;
- the commands that download stop and give the reason.

All other work is the same. You install the files from disk.

| Who | How | Can the user change it? |
|---|---|---|
| You | **Settings › Network › Work offline**, or `spacemissionstudio network --offline on` | Yes |
| An administrator, for every user of a computer | the file `/etc/spacemissionstudio/policy.json` (Linux) or `%ProgramData%\SpaceMissionStudio\policy.json` (Windows) containing `{"offline": true}` | No: the setting is shown ticked and locked, and the reason is given |
| An administrator or a script, for one session | the environment variable `SPACEMISSIONSTUDIO_OFFLINE=1` | No |

When the tool cannot read an administrator's policy file, it is
offline. `spacemissionstudio network` shows the policy in effect and its
reason.

## How it is enforced

- **One gateway.** All downloads of the tool go through
  `network.open_url`. It refuses a URL that is not https, or that is not
  one of the hosts of its purpose. In offline mode it refuses all URLs.
  A test fails if another module imports a networking library or calls
  `urlopen` (`tests/test_network.py`).
- **A guard on all Python code.** The command line and the GUI turn on a
  Python audit hook (PEP 578). The hook sees each name lookup, connection
  and listening socket of all Python code in the process: the tool's,
  Basilisk's and a plugin's. It refuses a connection to another computer,
  except when a download's permit for that host is open on the same
  thread. It refuses a listening socket on all addresses except
  127.0.0.1. The processes that the tool starts (runs, Monte Carlo
  workers) also have the guard.
- **The web views load only the app's own pages.** The installers draw
  the plots and the 3D views in C++, without a web view. An installation
  from source draws them in Qt WebEngine (Chromium). A request interceptor blocks each
  request that is not for a local file. Chromium starts with its
  background requests off (`--disable-background-networking`,
  `--disable-component-update`, `--disable-domain-reliability`,
  `--no-pings`, `--dns-prefetch-disable`; `gui/webengine_setup.py`).
- **Basilisk's import-time request.** Up to version 2.12, Basilisk
  asked github.com for its release tag when a program imported it. Version
  2.13.0, which the app uses, asks only when it downloads a file. So the
  app no longer needs a guard for that request (decision B213-14).
  `tests/test_offline.py` fails if the request comes back.

## The network log

The tool writes each allowed network use, and each refused attempt, to
`~/.spacemissionstudio/logs/network.log`. At 1 MB (about 10,000 lines)
the log becomes `network.log.1`, which replaces the older one, and a new
log starts. Each line has these items:

- the time (UTC);
- `permit` or `refused`;
- the download (`-` for an attempt outside a download, `web view` for a
  blocked page request);
- the host or the address.

**Settings › Network › Open the network log** opens the file. A session
without a download writes no line.

## What this does not cover

- **Code that is not Python.** The guard sees only Python code. The
  Basilisk C++ modules that the app uses make no network calls in a run.
  The [ground link](../models/ground-link.md) and the link to
  [cFS](../models/cfs.md) are C++ too. They have no way to use another address
  than 127.0.0.1, and tests check that.
  The interceptor and the flags above control Chromium, not the guard.
- **Your own scripts.** A script that imports the package (the
  [Python API](../api.md)) has no guard, except when it calls
  `spacemissionstudio.network.install_guard()`. Offline mode still
  applies to the downloads of the tool.
- **The page of the software centre.** The `.deb` installs AppStream
  metadata
  (`/usr/share/metainfo/io.github._0h3xn4.SpaceMissionStudio.metainfo.xml`)
  with the addresses of four screenshots on raw.githubusercontent.com. A
  software centre (Ubuntu App Center, GNOME Software, KDE Discover) can
  download them when it shows the page of the app. SpaceMissionStudio
  does not read the file and downloads nothing for it.
- **Not a sandbox.** The policy file controls the tool, not the
  computer. A person who can run their own programs can use the network
  with them. Where the network must be closed, also close it at the
  operating system or the firewall.

## How it is tested

| Test | What it shows |
|---|---|
| `tests/test_network.py` | Only the reviewed modules can reach the network; each download's URLs are among its hosts; the gateway refuses other hosts and http; the policy, its precedence and its lock; the guard's refusals, its permits per thread and per host, and a child process inheriting it; `spacemissionstudio network` |
| `tests/test_offline.py` | Validating, exporting and running a template need no network; a guarded run leaves the network log empty; the GUI starts with the download question declined and nothing is fetched. CI also runs it in a network namespace with no interface |
| `tests/gui/test_network_gui.py` | **Settings › Network**, the locked policy, Download and the start-up card offline; a web view's request for another computer is blocked and logged; Chromium's flags |
| `scripts/network_audit.py`, in CI on Linux | Every `connect`, `sendto`, `sendmsg` and `bind` of every process of a full GUI session (start-up with the download question unanswered, runs, plots, Compare, a Monte Carlo batch in worker processes, the 3D view, an IDM-CIC import, every Settings section) and a full command-line session, recorded by `strace` in a network namespace with no interface. A call to any address but this computer's, any DNS query, a connection to a local proxy or a socket other computers could reach fails the job, after a self-test shows a deliberate attempt is seen. The report lists every program started (Chromium's `QtWebEngineProcess` among them) and every call |
| `scripts/network_audit.py --method guard`, in CI on Windows | The same sessions; the guard's log must stay empty (Python code only) |
| `tests/test_network_audit.py` | How the audit classifies each kind of call |

The first audit was on 2026-11-09 (Linux, Python 3.14, Basilisk 2.12.0).
It traced 53 processes and threads in the command-line session and 135
in the GUI session (two of them Chromium's). It found 34 network calls, all to this
computer:

- Basilisk's import-time request to a closed local port (not since 2.40.0);
- the sockets of the Monte Carlo workers;
- Chromium's requests for the local D-Bus;
- the requests to the kernel for the network interfaces;
- the requests to the local name-service cache (absent).

It found no call to another computer.

## Check it yourself

You do not have to trust the tests above. Do one of these checks on a
computer of your own.

**Linux, every call of every process (about 3 minutes).** Before you
start: a source installation with Basilisk, the `gui` extra and the
reference data, and `strace` (`sudo apt install strace`). Then run:

```bash
cd SpaceMissionStudio
python scripts/network_audit.py --out network-audit --self-test
```

The script prints the report (also in `network-audit/report.md`; the
raw record is `network-audit/strace.*.txt*`). `PASSED` means that no
process called, or tried to call, another computer. Where the system
restricts unprivileged user namespaces (Ubuntu 24.04), first run
`sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`.

**Any computer, with the firewall.** This is the strongest check,
because it needs nothing from this project. Use a virtual machine or a
spare computer:

1. Compare the checksum of the installer with `SHA256SUMS-linux` or
   `SHA256SUMS-windows`.
2. Install SpaceMissionStudio from the installer.
3. Block all outgoing traffic, and log the blocked traffic:
   - **Windows:** Windows Defender Firewall with Advanced Security:
     *Properties*, each profile: *Outbound connections: Block*; *Logging*:
     *Log dropped packets: Yes* (the log is
     `%systemroot%\system32\LogFiles\Firewall\pfirewall.log`). For a log
     with the program's path, also install Sysmon and read event 3
     (*Network connection*) in the Event Viewer.
   - **Linux:** for example with nftables:
     `sudo nft add table inet audit`,
     `sudo nft add chain inet audit out '{ type filter hook output priority 0; policy accept; }'`,
     `sudo nft add rule inet audit out oif != lo log prefix "sms-audit " drop`;
     blocked packets appear in `journalctl -k | grep sms-audit`.
4. Use SpaceMissionStudio as usual, for as long as necessary. Open your
   scenarios, run them, read the results and export them. Do not answer
   the start-up question, or choose **Not now**.
5. Read the log of the firewall. It must have no line from
   SpaceMissionStudio (`spacemissionstudio`, its `python`, or
   `QtWebEngineProcess`). Lines from other programs of the computer can
   occur.
6. Click **Download...** one time. The download must fail. The network
   log (**Settings › Network › Open the network log**) shows the one host
   that it tried. The log of the firewall shows the same host.

**Offline mode.** Set offline mode for all users as above. Then check
that **Download...** is off, and that `spacemissionstudio network` says
`Offline` and who set it.

---

**Next:** [Data, standards and the offline policy](data-and-standards.md) ·
[Known limitations](limitations.md) ·
[Documentation index](../README.md)
