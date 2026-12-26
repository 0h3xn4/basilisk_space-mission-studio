## A firmware project's own build commands (SW-20, 2026-12-26)

- **OBC-1 The commands run only after the user agrees to the exact
  commands and folder, on that computer.** The project's coordinator picked
  this, not the owner. It can still change before release 2.34.0. The
  scenario file can come from someone else, so opening or validating it
  must never run a program.
- **OBC-2 The agreement stays on the computer.** It is in
  `~/.spacemissionstudio/fil/build-commands.json`, never in the scenario
  file. A file that carried its own agreement would protect nobody.
- **OBC-3 A change asks again.** The agreement is for the folder, each
  command and the program. A changed Makefile does not ask again: it
  changes with each edit of the firmware, as the C files do.
- **OBC-4 The commands work on a copy of the sources.** The user's folder
  keeps its state, and the record's hashes are those of the files built.
  Hidden folders and folders whose name starts with `build` are left out.
- **OBC-5 No shell.** Each command is an argument list, so the text shown
  is what runs. A script of the project can hold pipes.
- **OBC-6 The app gives its own files as lists.** `sms_firmware.cmake` and
  `sms_firmware.mk` name the sources, include folders, defines and
  libraries. The user's build system keeps its own flags and structure.
- **OBC-7 A build with own commands is never reused.** The app cannot see
  each tool and file that they depend on. The user's build system starts
  from an empty copy each time.
- **OBC-8 The flag `--run-build-commands` on the command line.** Without
  it, and without an agreement from the app, the command ends with exit
  status 1 and names the commands. A CI job then says openly that it runs
  them.
- **OBC-9 The 32-bit comparison needs the app's own build.** The app cannot
  tell another build system which word size to use.
