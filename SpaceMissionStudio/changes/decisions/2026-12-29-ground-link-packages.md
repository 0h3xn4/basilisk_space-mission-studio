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
