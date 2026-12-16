## The Visual Studio lookup says why it found nothing (CI watch, 2026-12-15)

On 2026-12-15 the test
`test_msvc_is_found_through_vswhere_and_passes_the_probe` failed once on
GitHub's `windows-2025-vs2026` runner (CI run 49648864439, job
152917139786) with "vswhere.exe found no Visual Studio with the C++ x64
tools", and passed on the same image in five other jobs that hour. The
lookup returned `None` on six different paths without saying which, so
the log could not tell why. The five passing jobs measured the lookup at
5.45, 5.67, 6.80, 6.89 and **55.41 s**; the time limit of each step was
60 s. The failing job's test session took as long as the 55 s one's
(about 24 min), and this change's own CI run measured 41.32 s. A
timeout is thus the likely cause, not a proven one; the next failure
names its cause itself.

- **MSVC-1. `fil.compilers.visual_studio_lookup()` returns a
  `VisualStudioLookup`: the candidate or `None`, an outcome word
  (`found`, `not-windows`, `no-installer`, `no-c++-tools`,
  `vswhere-failed`, `vswhere-timeout`, `no-vcvars64.bat`,
  `vcvars64.bat-failed`, `vcvars64.bat-timeout`, `no-cl.exe`), a reason,
  and per program run its exit code (or that it was stopped), its time
  and the last 600 characters of its output.** `describe()` puts them on
  a few lines; the Windows test uses it as its failure message and
  writes it into the test report (`msvc_lookup`).
  `_visual_studio_candidate()` stays as the candidate of the lookup.
  **Why:** a CI failure must explain itself without a re-run.
- **MSVC-2. `vcvars64.bat`'s own output is no longer thrown away:
  `cmd.exe` runs `"vcvars64.bat" 2>&1 && echo SMS-VCVARS64-ENVIRONMENT&&
  set`, and the lines before the mark are the batch file's output, the
  lines after it its environment.** The step now runs through
  `fil.compilers._run` (which takes a whole command line as a string on
  Windows), so at the time limit the batch file and every program it
  started are stopped (`taskkill /T`), not only `cmd.exe`. **Why:** the
  batch file's `[ERROR:...]` lines say why it failed; one pipe and one
  mark need no temporary file.
- **MSVC-3. The time limit of `vswhere.exe` and of `vcvars64.bat`
  (`VISUAL_STUDIO_TIMEOUT_S`) is 180 s instead of 60 s, and Cancel
  stops the Visual Studio step (`candidates(cancelled=...)`, passed on
  by `find_compilers`).** This replaces the sentence of decision FIL-19
  that the Visual Studio step is not stopped. **Why:** 55 s was measured
  on a passing runner; a limit three times the slowest measurement
  leaves room for a busy machine. A longer limit is only acceptable when
  Cancel and a closing window need not wait for it (FIL-19).
- **MSVC-4. An installed Visual Studio whose C++ compiler cannot be set
  up (every outcome but found, not-windows, no-installer and
  no-c++-tools) adds a note to the search: "Visual Studio's C++
  compiler could not be set up: <reason>".** Settings › Firmware shows
  the notes after the summary. **Why:** before, such a Visual Studio was
  left out of the list without a word. No Visual Studio, or one without
  the C++ tools, is a normal machine and gets no note.
