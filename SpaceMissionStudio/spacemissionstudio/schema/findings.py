#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""Structured warnings (the transparency plan, Phase 5a): each warning
names the rule it comes from.

A :class:`Finding` is the warning's text, as before, so every list of
warnings, file and message is unchanged. It also carries:

* ``rule_id``, the rule's name in :data:`RULES`;
* ``actual``, the value the rule found (with its unit), if it has one;
* ``limit``, the value it was compared with (with its unit), if it has one.

A :class:`Rule` says what the rule is, why it matters, how to fix what it
found and how to override it, and names the parameter that sets its
limit, if one does. :func:`explanation_lines` gives all of it as text, as
``spacemissionstudio validate --explain`` prints it.

The module is in ``schema/`` because the scenario's own validation, at
the bottom layer, raises findings; ``engine.findings`` re-exports every
name (audit CQ-04).

Pre-run checks never block a run: a warning is advice. The run refuses
only what it cannot do, and says so in its own error. A run's own
warnings (re-entry, a drift, the space-weather sources read) are
findings too: they say how to read its results.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """One rule a check applies."""

    rule_id: str
    rule: str  # what the rule is
    why: str  # why it matters
    fix: str  # how to fix what it found
    override: str = "A warning does not stop the run: run it as it is if the setup is intended."
    parameter: str | None = None  # the parameter that sets the limit, if one does


class Finding(str):
    """A warning's text, with the rule it comes from (module docstring)."""

    rule_id: str
    actual: str | None
    limit: str | None

    def __new__(cls, message: str, rule_id: str, actual: str | None = None, limit: str | None = None):
        if rule_id not in RULES:
            raise KeyError(f"no rule {rule_id!r}")
        finding = super().__new__(cls, message)
        finding.rule_id, finding.actual, finding.limit = rule_id, actual, limit
        return finding

    def __getnewargs__(self):  # pickling (Monte Carlo workers): rebuild with the rule
        return str(self), self.rule_id, self.actual, self.limit

    @property
    def rule(self) -> Rule:
        return RULES[self.rule_id]

    def to_dict(self) -> dict:
        """The warning and its rule as a record."""
        rule = self.rule
        record = {"message": str(self), "rule_id": self.rule_id, "rule": rule.rule, "why": rule.why,
                  "fix": rule.fix, "override": rule.override}
        if self.actual is not None:
            record["actual"] = self.actual
        if self.limit is not None:
            record["limit"] = self.limit
        if rule.parameter is not None:
            record["parameter"] = rule.parameter
        return record


def explanation_lines(warning: str) -> list[str]:
    """The rule behind ``warning``, one line per part; nothing for a plain
    string (a warning that has no rule yet)."""
    if not isinstance(warning, Finding):
        return []
    rule = warning.rule
    lines = [f"rule {rule.rule_id}: {rule.rule}"]
    if warning.actual is not None or warning.limit is not None:
        found = []
        if warning.actual is not None:
            found.append(f"found {warning.actual}")
        if warning.limit is not None:
            found.append(f"limit {warning.limit}")
        lines.append("; ".join(found))
    lines.append(f"why: {rule.why}")
    lines.append(f"fix: {rule.fix}")
    override = rule.override
    if rule.parameter is not None:
        override += f" The limit is the parameter {rule.parameter} (spacemissionstudio assumptions)."
    lines.append(f"override: {override}")
    return lines


# The override of a finished run's warnings.
_RESULT = "It is about the run as made: read its results with it in mind."
# The override of a scenario file's limit (schema.scenario): an error.
_REFUSED = ("It cannot be overridden: a scenario past the limit is refused. The limit is a constant of "
            "SpaceMissionStudio's code, not a parameter.")

RULES: dict[str, Rule] = {rule.rule_id: rule for rule in (
    Rule("check.not_run", "A check that fails to run says so, with the reason.",
         "Otherwise it would look passed.",
         "Correct the field the reason points to; the log has the full traceback.",
         override="It cannot be silenced: the check runs again on the next edit."),
    Rule("import.source_changed", "A value read from a file is checked against the file: it has not changed "
         "since the import (its SHA-256).",
         "The scenario still holds the values read then: a newer orbit determination or mass report would "
         "not be in the run.",
         "Import the file again (spacemissionstudio ccsds-import, or the 3D model's Import file...), "
         "or keep the values as they are if the earlier file is the one meant.",
         override="A warning does not stop the run: the values imported then are used, and the run records "
                  "that the file changed."),
    Rule("import.source_missing", "A value read from a file is checked against the file, where it is.",
         "Without the file the import cannot be checked: the values are as they were read, on another "
         "computer or before the file moved.",
         "Put the file back where the record says, or import it again from where it is now.",
         override="A warning does not stop the run: the values imported then are used, and the run records "
                  "that the file was not found."),
    Rule("import.device_defaults", "A device found in an IDM-CIC model has its performance values: from a "
         "catalog product, or set by the user.",
         "The model says what the device is and where it sits, not how it performs: without values it runs "
         "with Basilisk's defaults for its kind, which are not the device's.",
         "Open the device in the spacecraft's Sensors or Actuators and set its values, or select a catalog "
         "product there.",
         override="A warning does not stop the run: the device runs with Basilisk's defaults, and the run "
                  "records that."),
    Rule("import.power_defaults", "A power budget made by an IDM-CIC import has its panel efficiency and "
         "battery: set by the user.",
         "The model gives the panels' area and the equipment's power, not the cells' efficiency or the battery: "
         "the import made the power budget with the values the Scenario area gives a new one, which are not the "
         "spacecraft's.",
         "Open the spacecraft's Power page and set the panel efficiency, the battery capacity and its initial "
         "state of charge.",
         override="A warning does not stop the run: the power budget runs with those values, and the run "
                  "records that."),
    Rule("import.source_item_gone", "Each imported 3D model item is still in the file it was imported from.",
         "A re-import found the item gone from the file (removed or replaced there) and kept it rather than "
         "deleting it: the model may hold a part the design no longer has.",
         "Remove the item from the 3D model if it should go, or keep it: it is then yours, not the file's.",
         override="A warning does not stop the run: the item counts in the mass properties as it is."),
    Rule("small_body.ephemeris_missing", "A run about a small body needs its ephemeris installed.",
         "Without it the run stops at once.",
         "Download it in Reference data (Small bodies), or run 'spacemissionstudio small-bodies --fetch'.",
         override="The run cannot start without it."),
    Rule("small_body.shape_missing", "Polyhedral gravity needs the body's shape model installed.",
         "Without it the run stops at once.",
         "Download it in Reference data (Small bodies), or turn polyhedral gravity off.",
         override="The run cannot start without it."),
    Rule("orbit.inside_body", "An initial position must be outside the Earth.",
         "The spacecraft would start underground.", "Correct the position (in km from the Earth's centre)."),
    Rule("orbit.escape", "An initial state must give a closed orbit (negative orbital energy).",
         "An escape trajectory is rarely meant; a units mistake (m for km) gives one.",
         "Check the position and velocity and their units (km and km/s)."),
    Rule("orbit.perigee_below_surface", "An initial perigee must be above the Earth's surface.",
         "The orbit passes through the Earth.", "Raise the perigee (the semi-major axis or the eccentricity)."),
    Rule("orbit.perigee_reentry", "An initial perigee below the re-entry altitude re-enters within about an orbit.",
         "The run ends almost at once.", "Raise the perigee.", parameter="lifetime.reentry_altitude_km"),
    Rule("orbit.inclination_range", "An initial inclination is from 0 to 180 deg.",
         "Outside it the run flies the equivalent orbit (200 deg is 160 deg with the node and periapsis turned "
         "180 deg; -10 deg is 10 deg mirrored), so its results show another inclination than the file; a sign "
         "slip goes unnoticed (audit SIM-11).",
         "Set the inclination from 0 to 180 deg (above 90 deg is retrograde), and the node and periapsis to match."),
    Rule("space_weather.unreadable", "Drag with NRLMSISE-00 needs readable space-weather data.",
         "The run is refused without it.", "Download the data in Reference data, or choose another source.",
         override="The run cannot start without it."),
    Rule("space_weather.starts_late", "The space-weather data must start by the epoch.",
         "The run is refused.", "Move the epoch, or install data that covers it.",
         override="The run cannot start without it."),
    Rule("space_weather.ends_early", "The space-weather data must last to the run's end.",
         "The run is refused.", "Shorten the run, or install data that covers it.",
         override="The run cannot start without it."),
    Rule("earth_orientation.none", "An Earth-fixed frame (J2 and above, or ground stations) uses the IERS files.",
         "Without them it is IAU_EARTH, about 160 m/day off at 400 km.",
         "Download them in Settings > Reference data."),
    Rule("earth_orientation.not_covered", "The installed IERS files must cover the run.",
         "Outside them the Earth-fixed frame is IAU_EARTH, about 160 m/day off at 400 km.",
         "Download newer files in Settings > Reference data, or move the run into their span."),
    Rule("earth_orientation.predicted", "High-accuracy Earth orientation ends where the IERS files' data do.",
         "After that the run uses predicted values, of lower accuracy.",
         "Download newer files, or end the run before the date."),
    Rule("model.problem", "A spacecraft's 3D model must build.", "Its mass properties and facets come from it.",
         "Open the model (3D Model... in the app) and correct what the message names."),
    Rule("model.stale", "A spacecraft's applied 3D-model values must match its model.",
         "The run uses the stored values, not the model's.",
         "Open the model (3D Model... in the app) and press OK to apply it again, run "
         "'spacemissionstudio model --apply', or turn off applying it."),
    Rule("attitude.design_stale", "A spacecraft's attitude gains K and P must match the bandwidth and damping "
         "they were worked out from.", "The run applies the stored K and P, so the loop no longer has the bandwidth "
         "and damping the design shows.",
         "Open Attitude in the spacecraft's form and press Apply design again, or untick the design to keep the "
         "gains as they are."),
    Rule("attitude.gains_unused", "The control gains of a spacecraft are read by its attitude controller.",
         "The spacecraft's own flight software modules hold a controller, which has gains of its own.",
         "Set the gains in Software > Modules and modes, or untick the control gains in the spacecraft's form."),
    Rule("attitude.steering_too_fast", "A steering law must be slower than the rate servo that follows it.",
         "Above K1 = 4 P / I (mrpSteering) or P / I (prvSteering) the attitude does not settle near zero error.",
         "In Software > Modules and modes, make the steering law's K1 smaller or the rate servo's P larger."),
    Rule("attitude.gains_too_strong", "The attitude gains must give a stable loop at the flight software's step.",
         "The torque is held for a whole step. With too much gain for the step each correction overshoots by more "
         "than the error it corrects, until the run stops with values that are not finite.",
         "Lower K and P, take the app's own gains, or shorten the step."),
    Rule("attitude.own_design", "A controller of your own must give a stable loop at the flight software's step.",
         "With an unstable loop the spacecraft tumbles. A filter or a matrix that does not fit the step stops the run.",
         "In Attitude, under Controller, lower the gains, raise the rate gains, or move the filters to other "
         "frequencies until the table shows margins."),
    Rule("design.fov_obstructed", "A sensor's, camera's or antenna's field of view is clear of the spacecraft's "
         "own parts.", "A part in the field of view blinds a sensor, hides a target or blocks a link in that "
         "direction.", "Move or turn the item or the part, narrow the field of view if the item allows, or accept "
         "the blocked fraction and record why."),
    Rule("design.plume_impingement", "A thruster's plume cone is clear of the spacecraft's own parts.",
         "A plume on a part heats, contaminates and pushes it: a disturbance torque and a loss of thrust. Only "
         "the geometry is checked, not the plume's physics.",
         "Cant or move the thruster, move the part, or narrow the plume half-angle to the one the thruster's "
         "data give."),
    Rule("design.mass_over_limit", "The launch mass with its margins is within the mass limit.",
         "Above the limit the spacecraft cannot be launched as planned.",
         "Lower the mass, the propellant or the margins (with a reason), or check the limit and its source."),
    Rule("design.envelope_protrusion", "The stowed spacecraft is inside the launcher's envelope.",
         "A part outside the envelope can strike the fairing or the adapter.",
         "Stow the part closer in, move it, or check the envelope and its source."),
    Rule("design.launcher_limit", "The launch mass and the centre of mass are within the launcher's limits.",
         "The launcher's adapter is qualified for loads up to these limits.",
         "Move mass to bring the centre of mass in, lower the mass, or check the limits and their source."),
    Rule("design.wheel_capacity", "The reaction wheels hold the momentum the disturbance torques build up in an "
         "orbit.", "Wheels that saturate lose attitude control until their momentum is removed.",
         "Use larger wheels, remove momentum more often (magnetorquers or thrusters), or lower the disturbances "
         "(centre of pressure closer to the centre of mass, smaller residual dipole).", override=_RESULT),
    Rule("design.dipole_capacity", "The magnetorquers give at least the dipole that could remove one orbit's "
         "momentum.", "Below it the momentum builds up from orbit to orbit until the wheels saturate. The dipole "
         "needed is a lower bound: the field taken at its mean and always perpendicular.",
         "Use stronger magnetorquers, or lower the disturbances.", override=_RESULT),
    Rule("budget.placeholder", "A number the power budget uses (a power, a margin, the system margin, an "
         "efficiency, the distribution loss) is given, with its source.",
         "A placeholder (no number, or the source TBD) makes every total that needs it unknown; it is never "
         "counted as zero.",
         "Give the number and its source in the spacecraft's budgets section.",
         override="A warning does not stop the run: the budget shows the totals as unknown. A run that follows the "
                  "budget (budgets.run) and needs the number does not start (budget.run_unknown_load)."),
    Rule("budget.run_unknown_load", "A run that follows the power budget knows the load of every system mode and "
         "attitude mode it uses.", "An unknown load is never counted as zero, so the run does not start: the battery "
         "would look better than it is.",
         "Give the numbers the mode needs (Power › Power budget lists them), start in another mode, or let the run "
         "use the constant bus load.", override="None: the run stops with the same message."),
    Rule("budget.run_counted_twice", "A load of the run is in one place: in the system modes, or in the instruments, "
         "the transmitter, comms pointing, the array drives or the operations activities.",
         "The run draws each of them from the battery on top of the system mode's load, so an item in both counts "
         "twice.", "Leave the item out of the system modes (0 W while the run draws it), or set the other power to 0.",
         override="A warning does not stop the run: accept it when the modes leave these loads out."),
    Rule("budget.link_table_frequency", "The attenuation table a downlink uses is for the downlink's frequency.",
         "Attenuation by gases, clouds and rain changes with the frequency: at another one the link margin is wrong.",
         "Use a table for the downlink's frequency, or correct the frequency the table states.",
         override="A warning does not stop the run: the table's loss is used as it is."),
    Rule("budget.link_table_gases", "The atmospheric gases' loss is counted once.",
         "The attenuation table states that it includes the gases, and link.atmospheric_loss adds their loss again.",
         "Choose link.atmospheric_loss none, or a table without the gases.",
         override="A warning does not stop the run: both losses are taken."),
    Rule("budget.link_table_range", "The attenuation table a downlink uses has a row at each station's lowest "
         "elevation.", "Below its first row the loss is not the source's: it is the first row's, grown as the path "
         "through the atmosphere grows.", "Add a row at the lowest elevation, or raise the station's minimum elevation.",
         override="A warning does not stop the run."),
    Rule("budget.run_no_hold_power", "When one attitude mode has a hold power, each attitude mode the run holds has "
         "one.", "A mode without one adds nothing to the bus load, so its hold looks free beside the others.",
         "Give the attitude mode a hold power (0 W with its source when it needs none).",
         override="A warning does not stop the run."),
    Rule("budget.unit_not_in_mode", "Each system mode gives every equipment item with power modes one of them.",
         "An item a mode does not list has an unknown power in it, and so do the mode's totals; an IDM-CIC "
         "file can leave units unstated.",
         "Give the item a power mode in the system mode's units (an \"off\" mode at 0 W for an item that is off).",
         override="A warning does not stop the run: the mode's totals are shown as unknown."),
    Rule("budget.no_margin", "Each equipment item with power modes has a maturity, and the maturity a power "
         "margin.", "Without the margin the margined power and the source power with margins are unknown.",
         "Set the item's maturity, and give the category a power margin with its source in power_margins.",
         override="A warning does not stop the run: the budget shows the margined totals as unknown."),
    Rule("budget.mode_duty_sum", "When every system mode has a duty cycle, the duty cycles add up to 1.",
         "Otherwise the time-weighted average power cannot be computed: part of the time is in no mode, or "
         "counted twice.", "Correct the modes' duty cycles, or leave them out where they are not known.",
         override="A warning does not stop the run: the budget shows no average."),
    Rule("budget.mass_unknown", "Each equipment item the mass budget counts has a mass, with its source.",
         "An item with a placeholder mass has no line mass: the mass budget's totals leave it out and are "
         "incomplete.", "Give the item's mass and its source, or set mass_in_model when the 3D model holds it.",
         override="A warning does not stop the run: the run uses dry_mass_kg, not the budget."),
    Rule("analyses.note", "A model analysis says what it could not compute, and why.",
         "Its results leave that part out.", "Give what the note names (a field, a tracked body), or accept it.",
         override=_RESULT),
    Rule("thermal.shading", "The thermal model assumes no part shades another; faces another part can shade "
         "are listed.", "A deployed array or antenna that shades the bus changes its sunlight; the thermal "
         "model counts the full sunlight on every face, so those faces run warmer than they would.",
         "Turn on ray-traced shading (Thermal model › Solver › Ray-traced radiation, thermal.radiation.shading), "
         "or read their temperatures as upper bounds in sunlight.",
         override="Turning on ray-traced shading replaces it (decision TW-10); it cannot be silenced otherwise."),
    Rule("thermal.unassigned_face", "Every outer face of the 3D model belongs to a thermal node.",
         "A face in no node neither absorbs nor radiates: the spacecraft would lose a radiator or gain a "
         "blanket that is not there.", "Add its part to a node, or name a node for the face in the thermal "
         "model's faces."),
    Rule("thermal.missing_optics", "Every face of a thermal node has an absorptance and an emissivity.",
         "Without them the face's sunlight and emission are unknown; the solve refuses.",
         "Give the face a coating or values in the thermal model's faces, or a material with optics in the "
         "3D model.", override=_REFUSED),
    Rule("thermal.no_capacitance", "Every thermal node has a heat capacity.",
         "A node without mass or capacitance has no temperature of its own.",
         "Give the node capacitance_j_k, or a mass, or parts with mass.", override=_REFUSED),
    Rule("thermal.no_path_to_space", "Every thermal node can reject heat to space: through conductors, heat "
         "pipes or radiative links to a node with faces that radiate.",
         "A node that cannot reject heat warms without end under any dissipation.",
         "Connect it with a conductor or a radiative link, or give it outer faces."),
    Rule("thermal.not_converged", "The orbit-periodic start converges within the tolerance.",
         "Otherwise the result still depends on the starting temperature.",
         "Raise solver.max_orbits, or start from 'steady'.", override=_RESULT),
    Rule("thermal.step", "The solution changes by less than 0.5 K when the time step is halved.",
         "A larger change means the step is too long for the network's fastest node.",
         "Halve solver.time_step_s.", override=_RESULT),
    Rule("thermal.heater_power", "The heaters' orbit-average power fits in the mean surplus of the run's power "
         "budget.", "The run's power budget has no thermal heater in it: heaters that take more than its surplus "
         "drain the battery orbit by orbit.",
         "Lower the heaters' set points or power, insulate the node, or raise the power budget.", override=_RESULT),
    Rule("thermal.limit", "Each node stays within its operating and survival limits.",
         "A unit outside its operating range may not work, and outside its survival range may be damaged.",
         "Change the coatings, radiator area, conductors or heaters, and solve the case again.",
         override=_RESULT),
    Rule("thermal.margin", "Each node's predicted range, the computed range widened by the uncertainty margin, "
         "stays within its operating and survival limits (ECSS-E-ST-31C).",
         "The computed temperatures carry the model's uncertainty; a node that keeps its limits only without the "
         "margin is not shown to keep them.",
         "Change the design until the predicted range keeps the limits, or justify a smaller margin "
         "(thermal.margins.uncertainty_k).", override=_RESULT),
    Rule("tle.unreadable", "A TLE orbit must propagate with SGP4.", "The spacecraft has no initial state.",
         "Correct the two TLE lines."),
    Rule("tle.age", "A TLE far from the scenario epoch is flagged.",
         "SGP4 propagates the TLE to the epoch (ECSS-E-ST-10-09C 5.3.1b), and its accuracy drops with the span.",
         "Use a TLE closer to the epoch.", parameter="tle.age_warning_days"),
    Rule("drag.no_atmosphere", "Drag needs the Earth as the central body.",
         "The atmosphere models are the Earth's, so the run is refused around another body.",
         "Turn drag off for the spacecraft, or make the Earth the central body.",
         override="The run cannot start with it."),
    Rule("gravity.drag_point_mass", "Drag with point-mass gravity is flagged.",
         "J2 is far larger than drag, so the drag result is dominated by the missing term.",
         "Set the gravity degree to 2 or more."),
    Rule("recording.every_step", "Recording every step of a long run is flagged.",
         "It fills memory and the result files.", "Set 'Record every' (e.g. 600 s).", parameter="checks.many_samples"),
    Rule("recording.coarse", "Recording much coarser than the passes is flagged.",
         "A pass shorter than a few recording intervals shows coarsely or not at all.",
         "Record more often.", parameter="checks.coarse_recording_factor"),
    Rule("step.long", "A dynamics step above the limit is flagged.",
         "The orbit loses accuracy whatever the integrator tolerance (audit E3).",
         "Use a shorter step, and 'Record every' to keep fewer samples.", parameter="checks.long_step_s"),
    Rule("step.low_order", "With the rk2 integrator, a dynamics step above the limit is flagged, and so are "
         "thrusters that fire in pulses.",
         "rk2 is a fixed-step, second-order method: at the default 10 s step a one-day LEO orbit was 130 km off, "
         "and the run's energy check does not catch it (audit SIM-01). It also counts a thruster pulse shorter "
         "than a step as half a step.",
         "Use rkf78 (or rkf45), or a step at or below the limit.", parameter="checks.long_step_rk2_s"),
    Rule("step.euler", "The euler integrator is flagged for any orbit.",
         "euler is a first-order method: a one-day LEO orbit was thousands of km off even at a 0.1 s step "
         "(audit SIM-01).", "Use rkf78 (or rkf45)."),
    Rule("recording.rounded", "A recording interval that is not a whole number of dynamics steps is flagged.",
         "Results are recorded on dynamics steps only, so the interval is rounded up to the next whole number of "
         "steps (audit SIM-10).", "Set 'Record every' to a multiple of the dynamics step."),
    Rule("monte_carlo.processes", "Monte Carlo runs at most one process per CPU.",
         "Asking for more does not run more at once.", "Ask for no more processes than CPUs."),
    Rule("monte_carlo.nominal_outside", "A Monte Carlo dispersion of an absolute value (dry mass, drag or SRP "
         "coefficient) contains the spacecraft's own value: its bounds around it, a normal one's mean on it.",
         "A dispersion keeps its own numbers: when the spacecraft's value is edited, the batch still draws around "
         "the old one, and its runs are not variations of the spacecraft shown.",
         "Set the dispersion's mean or bounds around the spacecraft's value (Scenario > Monte Carlo), or set the "
         "spacecraft's value back."),
    Rule("passes.late_first", "A station whose first pass comes late in the run is flagged.",
         "Until then the run has no contact with it.", "Move the epoch or lengthen the run.",
         parameter="checks.late_first_pass_fraction"),
    Rule("passes.none_in_run", "A station with no pass in the run is flagged, with when the first comes.",
         "The run has no contact with it.", "Move the epoch or lengthen the run.",
         parameter="checks.pass_horizon_days"),
    Rule("passes.none_in_lookahead", "A station with no pass in the run or the look-ahead after it is flagged.",
         "The orbit may never be in view of it.", "Check the orbit and the station's minimum elevation.",
         parameter="checks.pass_lookahead_days"),
    Rule("formation.hill_pd_hold", "A hill_pd follower's thruster must hold its separation.",
         "A saturated PD law in orbit diverges.", "Use the mean_oe or drift_orbit law, or a stronger thruster."),
    Rule("formation.hill_pd_start", "A hill_pd follower's thruster must meet its law's command at the start.",
         "A saturated PD law can diverge.", "Start closer to the reference, lower the gain, or use another law."),
    Rule("navigation.restart", "A long run in segments restarts each segment's navigation errors at zero.",
         "Basilisk keeps simpleNav's error state private and clears it at each reset.",
         "Accept it, or shorten the run so it needs no segments."),
    Rule("navigation.blinding_no_tracker", "A drift while blinded needs a star tracker that can be blinded.",
         "Without a star tracker with a mount boresight and an exclusion angle the drift never starts.",
         "Give a star tracker a mount with a boresight and Sun, Earth or Moon exclusion angles, or set the drift to "
         "Off."),
    Rule("attitude.cmg_step_too_large", "Control moment gyros need a short dynamics step.",
         "The gimbals and the body exchange momentum faster than a longer step can follow; the run stops.",
         "Set the dynamics step at or below the size the message gives."),
    # Arms and booms (engine.arms, schema 39).
    Rule("arms.step_too_large", "The motors of an arm or a boom need a short dynamics step.",
         "A motor and a light body or segment move against each other faster than a longer step can follow; the run "
         "stops.", "Set the dynamics step at or below the size the message gives, or lower the motor's frequency."),
    Rule("arms.coarse_step", "The motor of a moving joint needs about ten dynamics steps for each of its periods.",
         "The motor gets its command once each step; with a longer step the joint follows it in jumps.",
         "Set the dynamics step at or below the size the message gives, or lower the motor's frequency."),
    Rule("arms.late_move", "The moves of an arm or a boom must end within the run.",
         "A move after the end does not happen, and one that has not ended is cut off.",
         "Start the move earlier, or lengthen the run."),
    # Docking and separation (engine.docking, schema 41).
    Rule("docking.step_too_large", "The ports of a joined pair need a short dynamics step.",
         "The springs of the port move the two spacecraft against each other faster than a longer step can follow; the "
         "run stops.", "Set the dynamics step at or below the size the message gives, or lower the port's frequency or its damping."),
    Rule("docking.late_release", "A separation must be before the end of the run.",
         "A separation after the end does not happen.", "Separate earlier, or lengthen the run."),
    Rule("docking.two_controls", "One spacecraft of a joined pair should control the attitude.",
         "Two controls on one body work against each other, and the port carries their difference.",
         "Set the flight software mode of one of the two spacecraft to no control."),
    Rule("docking.soft_arm", "The motors of an arm must hold what it carries.",
         "A joint motor is set for the arm alone. With a spacecraft on its end the same motor moves much more mass, so "
         "the arm swings slowly and far, and follows its moves late.",
         "Raise the drive frequency of the arm's segments, with a dynamics step as short as the run then asks for, or "
         "give the moves lower rates and accelerations."),
    Rule("docking.approach_step", "The position control of an approach needs a short step of the flight software.",
         "A longer step gives the force too late, and the control does not hold the path; the run stops.",
         "Set the step of the flight software at or below the size the message gives, or lower the frequency of the "
         "approach."),
    Rule("docking.late_approach", "An approach must start before the end of the run.",
         "An approach after the end does not happen.", "Start it earlier, or lengthen the run."),
    Rule("docking.dispersion_unused", "Spacecraft 2 of a docking that starts joined has no orbit or attitude of its own.",
         "Spacecraft 1 gives it its place, speed, attitude and rate at the start of the run.",
         "Disperse the state of spacecraft 1, or let the two join during the run."),
    Rule("payloads.other_values", "An instrument or a heat source with the name of a payload has the values of the payload.",
         "The payload was edited after its values were passed on, so the run counts with the old ones.",
         "Pass the values on again on Scenario › Payloads. Rename the instrument when it is another device."),
    Rule("sensors.sun_sensor_facing", "A Sun-pointing spacecraft needs a sun sensor facing the Sun-pointing axis.",
         "Otherwise none sees the Sun once pointed.", "Turn a sun sensor's normal toward the axis.",
         parameter="checks.css_facing_min_cosine"),
    Rule("sensors.sun_missing", "A coarse sun sensor needs the position of the Sun.",
         "The run calculates its reading from the Sun's ephemeris; without the Sun it stops before it starts.",
         "Add the Sun to the third bodies on Scenario › Environment, or remove the sensor."),
    Rule("attitude.sun_missing", "Sun pointing needs the position of the Sun.",
         "Without the Sun among the third bodies the guidance has no Sun direction, so the spacecraft never turns.",
         "Add the Sun to the third bodies on Scenario › Environment, or choose another attitude mode."),
    Rule("attitude.no_mode", "Actuators need an attitude mode.",
         "Nothing commands them without one; the run stops before it starts.",
         "Choose an attitude mode, or remove the actuators."),
    Rule("facets.unused", "Facets are used only by drag and SRP.", "With both off they change nothing.",
         "Turn on drag or SRP, or remove the facets."),
    Rule("station_keeping.no_drag", "Altitude station keeping needs drag to trip its deadband.",
         "With drag off the average altitude barely drifts.", "Turn on drag, or remove station keeping."),
    # A libration-point orbit's run (engine.libration_series, idea I42-12).
    Rule("libration.orbit", "A libration-point orbit starts on the periodic orbit of the circular restricted "
         "three-body problem.", "The real Sun, Earth and Moon do not move on circles, so the run's orbit is "
         "close to the periodic one but not the same.", "Nothing to fix: the note gives the periodic orbit's "
         "period."),
    Rule("libration.departed", "A spacecraft on a libration-point orbit stays within 1.5 times the orbit's "
         "largest distance from the point.", "Libration-point orbits are unstable: without station keeping a "
         "spacecraft leaves the orbit, typically within one revolution, and the results after that are no longer "
         "the orbit.", "Shorten the run, or add libration station keeping to the spacecraft (Orbit control)."),
    Rule("libration.station_keeping_unplanned", "Libration station keeping plans a burn at every planned time.",
         "With no burn the error that grows on the orbit is not removed; when its prediction finds no crossing of "
         "the x-z plane the spacecraft is already leaving.", "Plan burns more often (a shorter manoeuvre "
         "interval), or start closer to the orbit."),
    # A run's own warnings (engine.service, engine.long_run, engine.results).
    Rule("run.small_body_impact", "A spacecraft inside the small body's shape has hit it.",
         "The run integrates on through the body, so its results after the impact are not physical.",
         "Check the initial orbit and the maneuvers, or end the run before the impact.", override=_RESULT),
    Rule("run.surface_impact", "A spacecraft below the surface of the Moon or Mercury has hit it.",
         "They have no atmosphere, so an orbit is valid down to the surface. The run integrates on through the "
         "body, so its results after the impact are not physical.",
         "Raise the lowest point of the orbit, or end the run before the impact.", override=_RESULT),
    Rule("run.propellant_depleted", "Station keeping whose propellant runs out makes no more burns.",
         "From then on the orbit is not controlled.", "Carry more propellant, or shorten the run.",
         override=_RESULT),
    Rule("run.reentry_stopped", "A run stops when a spacecraft is below the run's re-entry altitude.",
         "Integrating on through the atmosphere would give non-physical results and could lose the whole run.",
         "Raise the orbit, or accept the re-entry: its time is known to within one check.", override=_RESULT,
         parameter="dynamics.reentry_altitude_km"),
    Rule("run.reentry_after", "A spacecraft below the run's re-entry altitude has re-entered.",
         "Its results after that are not physical.", "Raise the orbit, or end the run before the re-entry.",
         override=_RESULT, parameter="dynamics.reentry_altitude_km"),
    Rule("run.energy_drift", "A two-body-only run's orbital energy must keep its first value to within the "
         "tolerance.", "Two-body gravity conserves it exactly: a drift this large flags a numerical error, "
         "such as too long a step, not physics. With euler or rk2 the limit is "
         "dynamics.conservation_tolerance_fixed_step.", "Use a smaller dynamics step or a higher-order integrator.",
         override=_RESULT, parameter="dynamics.conservation_tolerance"),
    Rule("run.momentum_drift", "A two-body-only run's angular momentum must keep its first value to within the "
         "tolerance.", "Two-body gravity conserves it exactly: a drift this large flags a numerical error, "
         "such as too long a step, not physics. With euler or rk2 the limit is "
         "dynamics.conservation_tolerance_fixed_step.", "Use a smaller dynamics step or a higher-order integrator.",
         override=_RESULT, parameter="dynamics.conservation_tolerance"),
    Rule("run.above_atmosphere_table", "A spacecraft with drag whose perigee is above the tabular "
         "atmosphere's top has no drag there.", "Above its top the table's density is 0, so the orbit does not "
         "decay while it stays above.", "Use NRLMSISE-00 for an orbit, or a table that reaches its perigee "
         "(space_weather.atmosphere_table).", override=_RESULT),
    Rule("run.facet_shadowing_unmatched", "With facet_shadowing, each facet must have the name of a face of "
         "the 3D model, 'part: face'.", "A facet that matches no face is never shadowed: it pushes with its "
         "whole area whenever it faces the Sun or the flow.", "Take the facets from the 3D model, or rename "
         "the facet after its face.", override=_RESULT),
    Rule("detumble.unstable_step", "The B-dot detumble's gain times the flight software step over the smallest "
         "inertia must stay below 2, and the body must turn less than half a turn in one step.",
         "Past either limit the discrete B-dot law pushes the wrong way and may spin the body up "
         "(Yadav and Goyal, 2020, arXiv:2009.14292).", "Take a shorter flight software step or a smaller detumble gain_n_m_s.",
         override=_RESULT),
    Rule("detumble.not_ended", "A detumble ends when the body rate stays below its limit for the hold time.",
         "Until then the wheels get no torque, so the spacecraft is not pointed.",
         "Run longer, raise until_rate_deg_s, or use stronger torque rods.", override=_RESULT),
    Rule("run.cannot_shadow", "A tracked body whose radius Basilisk's eclipse does not know cannot shadow the "
         "spacecraft.", "Its shadow is left out of the sunlight, the eclipses, the solar panels and the "
         "solar radiation pressure.", "Accept it, or stop tracking the body (dynamics.shadowing_bodies).",
         override=_RESULT),
    Rule("link.atmospheric_low_elevation", "Below 5 deg elevation, the gases' attenuation is the one at 5 deg.",
         "ITU-R P.676-13 Annex 2 is for 5 deg and above; the loss lower down is larger than the one used, so the "
         "margin there is optimistic.", "Raise the station's min_elevation_deg to 5 deg, or accept it.",
         override=_RESULT),
    Rule("link.atmospheric_low_frequency", "Below 1 GHz, the gases' attenuation is the one at 1 GHz.",
         "ITU-R P.676-13 Annex 2 is for 1 GHz and above; the gases take less lower down (a few hundredths of a dB "
         "at the zenith at 1 GHz), so the margin there is pessimistic by at most that.",
         "Accept it, or choose link.atmospheric_loss: none for the link.", override=_RESULT),
    Rule("space_weather.daily_forecast", "A run that reads CelesTrak's 45-day forecast says so.",
         "Those days are a forecast, not observations.", "Accept it, or move the run into the observed days.",
         override=_RESULT),
    Rule("space_weather.monthly_forecast", "A run that reads NOAA's monthly F10.7 forecast says so.",
         "It fills months MSFC's prediction does not reach, with Ap held at the observed mean.",
         "Install MSFC's prediction in Reference data, or move the run into the months it covers.",
         override=_RESULT),
    Rule("space_weather.msfc_prediction", "A run that reads MSFC's prediction says so, with its percentile.",
         "Those days are a prediction at the percentile the scenario chooses, not observations.",
         "Choose the percentile the analysis needs (95, 50 or 5).", override=_RESULT),
    Rule("space_weather.msfc_repeated", "Past the end of MSFC's prediction its last months repeat.",
         "Those days repeat a past solar cycle (ESA AD10 Sec. 5.9), not a prediction.",
         "Install a newer MSFC prediction, or shorten the run.", override=_RESULT,
         parameter="space_weather.msfc_repeat_months"),
    Rule("magnetic_field.wmm_validity", "The magnetic field model (WMM) is valid for 5 years from its epoch.",
         "Outside those years magnetometer readings and torque-rod control use an extrapolated field.",
         "Use a WMM coefficient file whose years cover the run, or move the run.", override=_RESULT),
    Rule("data.changed_since_install", "A data file a run reads must be the one installed.",
         "Its SHA-256 differs from the one recorded when it was installed, so the run may not be reproduced.",
         "Reinstall it in Reference data.", override=_RESULT),
    Rule("lifetime.tabular_atmosphere", "A lifetime with the tabular atmosphere decays the orbit through one "
         "profile with no solar activity.", "The solar cycle is not in it, and above its top the density is 0: "
         "an orbit above it never decays.", "Use NRLMSISE-00 for a lifetime.", override=_RESULT),
    Rule("lifetime.constant_atmosphere", "A lifetime with the constant atmosphere decays the orbit through one "
         "density at every altitude.", "Neither altitude nor solar activity changes it, so the lifetime only "
         "shows the scale.", "Use NRLMSISE-00 for a lifetime.", override=_RESULT),
    Rule("lifetime.space_weather_ends", "A lifetime estimate looks ahead only as far as the real space-weather "
         "data goes.", "Past it there is no density to decay the orbit with: nothing is made up.",
         "Install space-weather data that reaches further, or read the estimate as covering the shorter span.",
         override=_RESULT),
    # The scenario file's limits (schema.scenario, engine.constellation): errors.
    Rule("schema.duration_max", "A run lasts at most 3660 days (about 10 years).",
         "Runs past 100 days are chains of shorter simulations (engine.long_run); no derivation recorded for "
         "the 10 years.", "Shorten the run (sim_settings.duration_days).", override=_REFUSED),
    Rule("schema.single_run", "A run that cannot be split into segments lasts at most 100 days: one around a "
         "small body, or with a mission sequence, phasing keeping, an ROE formation or optical navigation.",
         "One Basilisk run keeps time in nanoseconds in a double, exact only to about 104 days; past that its "
         "times are NaN. Longer runs are split, which these cannot be.", "Shorten the run.", override=_REFUSED),
    Rule("schema.step_min", "The dynamics step is at least 0.001 s, the editor's least.",
         "A smaller step was accepted and asked for 86 400 billion steps a day (audit R9).",
         "Use a step of 0.001 s or more.", override=_REFUSED),
    Rule("schema.atmosphere_table_file", "The atmosphere table 'user' needs its file.",
         "Without a file there is no density for the drag (decision AT-1).",
         "Set space_weather.atmosphere_table_file, or choose a published table.", override=_REFUSED),
    Rule("schema.constant_density", "The constant atmosphere needs a density above 0 and at most 10 kg/m^3.",
         "Sea level is about 1.2 kg/m^3: a larger value is a mistyped one (decision AT-2).",
         "Set space_weather.constant_density_kg_m3.", override=_REFUSED),
    Rule("schema.override_kind", "An override is a value, a message or a module.",
         "The build knows how to replace these three, and nothing else (decision OV-1).",
         "Set the override's kind to value, message or module.", override=_REFUSED),
    Rule("schema.override_reason", "Each override gives its reason.",
         "An override replaces what the scenario's fields build; the reason says why, in the provenance and "
         "in Explain (decision TR-5).", "Write why the override is needed in its reason.", override=_REFUSED),
    Rule("schema.override_target", "An override names its target as Run › Pipeline does.",
         "The build finds the module by its tag, then the attribute or the output message after the dot.",
         "Copy the module tag (and the attribute or message) from Run › Pipeline.", override=_REFUSED),
    Rule("schema.override_source", "An override takes the source of its kind only: a value, a file or a "
         "plugin.", "One source per override says what replaces the target, without doubt (decision OV-1).",
         "Keep the value for a value, the file for a message, the plugin for a module.", override=_REFUSED),
    Rule("schema.override_value", "A value override is a finite number or a list of 1 to 36 finite numbers.",
         "The build writes it into a module's attribute, which holds numbers (decision OV-2).",
         "Give a number, or a list of numbers as long as the attribute.", override=_REFUSED),
    Rule("schema.override_file", "A message override reads a CSV file.",
         "The playback module reads a time series with one column per payload field (decision OV-6).",
         "Name a .csv file; Run › Pipeline can write a start file for the message.", override=_REFUSED),
    Rule("schema.override_plugin", "A module override names an installed plugin's override as "
         "\"<plugin>:<override>\".", "The scenario holds no code: the code is in an installed plugin "
         "(decision TR-5).", "Name the plugin and its override, as \"acme:guidance\".", override=_REFUSED),
    Rule("schema.override_twice", "A target has one override, and a replaced module has no other.",
         "Two overrides of one target leave it unclear which one the run used (decision OV-3).",
         "Keep one override of the target.", override=_REFUSED),
    Rule("schema.dispersion_attribute", "A module attribute has one dispersion, and no override sets it.",
         "A draw writes after the build, so it would write over the override; two draws of one target leave it "
         "unclear which one the run used (decision MCA-2).",
         "Keep one dispersion of the attribute, or remove its override.", override=_REFUSED),
    Rule("schema.ephemeris", "The planetary ephemeris is DE430 or DE440.",
         "The run reads the Sun, Moon and planets from one of these two JPL files (decision EPH-1).",
         "Set sim_settings.ephemeris to DE430 (the default) or DE440.", override=_REFUSED),
    Rule("schema.gravity_order", "The order of the gravity field is from 0 to its degree, or empty for the "
         "degree.", "A field has no term of an order above its degree (decision GO-1).",
         "Clear the order, or set it from 0 (zonal terms only) to the degree.", override=_REFUSED),
    Rule("schema.task_rate_range", "The environment and flight software rates are from the dynamics step to "
         "86 400 s, or empty for every dynamics step.",
         "A model cannot run more often than the dynamics task that moves the spacecraft (decision TRATE-1).",
         "Clear the rate, or set it to the dynamics step or longer.", override=_REFUSED),
    Rule("schema.task_rate_multiple", "The environment and flight software rates are whole numbers of "
         "dynamics steps.",
         "The tasks then run on the same ticks as the dynamics, so a held value always covers whole steps "
         "(decision TRATE-1).", "Set the rate to a multiple of the dynamics step.", override=_REFUSED),
    Rule("schema.ephemeris_span", "A run with bodies other than the central one stays inside the planetary "
         "ephemeris (DE430 or DE440): 1550-01-01 to 2650-01-24.",
         "Outside it SPICE stops the whole process, the window with it, and unsaved work is lost (audit SIM-02).",
         "Check the epoch's year; or shorten the run; or remove the third bodies.", override=_REFUSED),
    Rule("schema.spacecraft_max", "A scenario has at most 1000 spacecraft.",
         "Far above any real scenario (the templates have at most 6): the limit stops a mistyped or damaged "
         "input (audit R9).", "Check the count; split a larger constellation into several scenarios.",
         override=_REFUSED),
    Rule("schema.description_max", "A scenario's description has at most 100 000 characters.",
         "Far above any real description: the limit stops a damaged input (audit R9).",
         "Shorten the description.", override=_REFUSED),
    Rule("schema.file_size_max", "A scenario file is at most 20 MB.",
         "Far above any real scenario file (the templates are at most 27 KB): a damaged or wrong file is "
         "refused after reading one byte past the limit, never whole (audit R9).",
         "Check that it is a scenario file.", override=_REFUSED),
    Rule("schema.name_length", "A name has at most 64 characters.",
         "Names become file names and the first part of series names (audit R8).", "Use a shorter name.",
         override=_REFUSED),
    Rule("sweep.points", "A parameter sweep makes at most its point limit of points (400 unless "
         "sweep.point_limit says otherwise, at most 10,000).",
         "Every point is a whole run: a grid multiplies the values of its variables, and a mistyped count makes "
         "a sweep of days (decision PS-2).", "Use fewer values, or raise sweep.point_limit.", override=_REFUSED),
    Rule("schema.data_name_length", "A data-handling instrument's name has at most 127 characters.",
         "Basilisk's DataNodeUsageMsgPayload.dataName holds 128 characters, with the terminating null.",
         "Use a shorter name.", override=_REFUSED),
    Rule("schema.monte_carlo_runs", "A Monte Carlo batch has at most 100 000 runs.",
         "The editor's own range: the limit stops a mistyped count (audit R4).", "Ask for fewer runs.",
         override=_REFUSED),
    Rule("schema.monte_carlo_threads", "A Monte Carlo batch asks for at most 256 processes.",
         "The editor's own range: the limit stops a mistyped count (audit R4). The batch uses at most one "
         "process per CPU in any case.", "Ask for fewer processes.", override=_REFUSED),
    Rule("schema.roe_chief_eccentricity", "An ROE formation's chief has an eccentricity of at most 0.01.",
         "The ROE guidance (engine.roe) is the near-circular one.",
         "Use a near-circular chief orbit, or another formation control.", override=_REFUSED),
    Rule("lifetime.ground_in_step", "An orbit that reaches the ground within one decay step re-enters within it.",
         "The re-entry time is known to within that step.", "Accept it: the step is the estimate's own.",
         override=_RESULT),
)}


# A run's own findings that make its results invalid or partial (audit
# 2026-12 HF-01): the run ended early, or its results after a time are not
# physical. A run with one of these is "done with problems", not "done", in
# the GUI, and ``spacemissionstudio run`` ends with exit status 6
# (cli.EXIT_RESULTS_AFFECTED). The other findings say how to read results
# that are valid.
RESULTS_AFFECTED_RULES = frozenset({"run.reentry_stopped", "run.reentry_after", "run.small_body_impact",
                                    "run.surface_impact"})

# Initial states that cannot be flown (audit 2026-12 HF-01, decision (b)):
# the GUI asks "Run anyway?" before a run starts, and
# ``spacemissionstudio validate`` ends with exit status 5
# (cli.EXIT_CHECK_FAILED). The run itself still runs them, as before.
NOT_FLYABLE_RULES = frozenset({"orbit.inside_body", "orbit.escape", "orbit.perigee_below_surface"})


def results_affected(warnings) -> list[Finding]:
    """The findings in ``warnings`` that make a run's results invalid or
    partial (:data:`RESULTS_AFFECTED_RULES`), in their order; plain
    strings have no rule and are never one."""
    return [w for w in warnings or () if isinstance(w, Finding) and w.rule_id in RESULTS_AFFECTED_RULES]


def not_flyable(warnings) -> list[Finding]:
    """The findings in ``warnings`` that say an initial state cannot be
    flown (:data:`NOT_FLYABLE_RULES`), in their order."""
    return [w for w in warnings or () if isinstance(w, Finding) and w.rule_id in NOT_FLYABLE_RULES]


# Known, accepted approximations that every run of a kind reports (audit
# 2026-12 HF-12): no IERS Earth-orientation data or predicted values, a
# forecast or prediction of space weather. They are Notes, not Warnings:
# the window lists them under the warnings and does not count them, so that
# a routine "4 warnings" does not hide one that matters. Files and the
# command line keep every finding as before.
NOTE_RULES = frozenset({"libration.orbit", "earth_orientation.none", "earth_orientation.predicted", "space_weather.daily_forecast",
                        "space_weather.monthly_forecast", "space_weather.msfc_prediction"})

# The levels of a warning, most serious first (level()).
LEVELS = ("results", "warning", "note")


def level(warning) -> str:
    """The level of ``warning``: "results" (results affected: the run's
    results, or a run's from this initial state, are invalid or partial),
    "note" (a known approximation, :data:`NOTE_RULES`) or "warning"
    (everything else, a plain string too)."""
    rule_id = getattr(warning, "rule_id", None)
    if rule_id in RESULTS_AFFECTED_RULES or rule_id in NOT_FLYABLE_RULES:
        return "results"
    if rule_id in NOTE_RULES:
        return "note"
    return "warning"
