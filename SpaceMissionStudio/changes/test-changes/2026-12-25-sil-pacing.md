## SIL real-time pacing (idea I42-23)

- New in `test_sil_contract.py`: the pacer waits for each step's time on
  a fake clock and counts a late step.
- New in `test_sil.py`: `sil --pace 30` holds a 60 s run of template 07
  to about 2 s, with exact answers. The report and the summary give the
  pace, and a pace of 0 is refused.
- Changed in `gui/test_sil_widgets.py`: the form's Pace reaches the run
  options.
