## 2026-12-29: ground link, the packages (GL-63 and GL-64)

Milestone 6 of `docs/ground-link/GROUND_LINK_PLAN.md`.

- **GL-63. The build of each installer looks for code of a ground tool and
  stops when it finds some.** `packaging/check_no_ground_tool.py` finds Java
  files, packages and imports of the tools, notices of the AGPL and class
  names of Yamcs. It also finds the tools that only build the link (GL-12).
  Its list `ALLOWED` names each file of the app that may name a tool, with the
  reason. The licence workflow checks the wheel in the same way.
- **GL-64. A change of the link's C++ code builds the Windows setup program.**
  The setup bundles the extension, so the licence gate and the installed app
  are tested with it before a merge.
- **GL-65. The count of the Python calls in a step sees every thread.** The
  trial counted with `sys.setprofile`, which misses the thread in which
  Basilisk steps. The test counts with `sys.monitoring`. The link adds no
  Python call: templates 07 (194 calls in each step) and 48 (304) have the
  same calls with it. One case has 10 more: template 48 when the ground tool
  may send commands. The app's model of the stored data then reads one more
  message for each of its two instruments that a command can switch, as it
  does for a plan. It works in simulated time, so NP-1 does not apply to it.
- **GL-66. The how-to has steps for Yamcs on Windows.** The makers of Yamcs
  give a package for Linux only. Its one part that needs Linux is the library
  of its database. The same library on Maven Central, from the same makers,
  also has the version for Windows. So step 1 replaces that file, and Yamcs
  starts with `java` in place of its script. The app contains neither file.
  The check for code of ground tools (GL-63) lets this one page have the
  address of the file, which has a class name of Yamcs in it.
