## Firmware in the loop: the New Firmware Test wizard (FW-1 to FW-7, 2026-12-25)

No test checks less than before.

- New: `test_fil_starter.py`. The choices of template 07 and none for
  template 01. Starter files keep a file there, and a second write
  changes nothing. Ids of their own and a relative folder. The wheel
  starter builds without a warning, and the attitude starter builds.
- New: `gui/test_firmware_wizard.py`. The steps go in order and Create
  gives the project. A wrong entry name is refused, and the attitude
  entry fields are off. A scenario with nothing to test says so. The
  window adds the project and Undo takes it back.
- Changed: `gui/test_dialogs_fit_the_screen.py` checks the wizard on a
  small screen. `gui/test_feature_access_gui.py` reads the `software.`
  command ids, and the feature-access page names the firmware commands.
  The Tools menu holds them, as `gui/test_menu_bar.py` asks.
