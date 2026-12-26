## SIL debug telemetry (FSW review slice SW-12)

- **SD-1 Debug values go to standard output, not into the frames.**
  Each call prints `SMSDBG <timeNs> <name> <value>`. **Why:** the review
  asked for no contract change. Programs built for contract 1 keep
  working, and a program of your own can print the same lines.
- **SD-2 The harness stamps each line with the step it runs.** The host
  sets the time before each reset and step (`fsw_debug_set_time`).
  **Why:** the code that calls `fsw_debug` need not know the time.
- **SD-3 The values are read after the run, from the program's output
  file.** The Program output tab shows the output without them.
  **Why:** the run's timing stays as it was. The output file holds every
  line, so none is lost to a full pipe.
- **SD-4 A run keeps at most 64 names and 200,000 values per name.**
  Lines that do not parse are counted, not guessed at. **Why:** a loop
  that prints each step must not fill the memory or the report.
- **SD-5 The values are plotted with the residuals and kept in the
  report only when there are some.** **Why:** every other report and its
  JSON stay as before. The plots of a SIL run are already on the
  Residuals tab.
- **SD-6 `fsw_debug` lives in the SIL harness (`fsw_sil.c`).** On the
  target, the engineer gives their own version or an empty one.
  **Why:** C99 has no portable weak symbol, and MSVC has none at all.
