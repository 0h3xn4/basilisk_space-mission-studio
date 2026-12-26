## A selectable model in place (TR-R4-20)

- **MIP-1 (one field):** `gui/model_choice.py` `ModelChoiceField` lists the
  models of one choice (`config.models`) by title, with each model's
  method and assumptions in its tooltip, and shows the one in effect
  (`registry.effective`). It reads the file and its values from the
  Assumptions page, so every page shows what that page shows.
- **MIP-2 (writing):** a choice goes into the project configuration
  file with `config.files.set_value`; the default choice comments its
  line out (`reset_value`), as Reset on the Assumptions page does. The
  page then sends `configuration_edited`, and the scenario editor reads
  the file again (`reread_configuration`), so the next validation gives
  every page the new value. Without a configuration file the field is
  off and says where to name one; nothing is written outside that file.
- **MIP-3 (where):** the three choices whose page computes with them:
  `dynamics.shadowing_bodies` (Scenario › Environment, under the third
  bodies), `link.atmospheric_loss` (Comms › Link budget) and
  `propellant_budget.margin_policy` (the propellant budget). The power
  degradation model and the Monte Carlo statistics stay on Scenario ›
  Assumptions: no page of their own computes with them yet.
- **MIP-4 (no file change):** the choices were already parameters of the
  configuration file, so no format, schema or result changes.
