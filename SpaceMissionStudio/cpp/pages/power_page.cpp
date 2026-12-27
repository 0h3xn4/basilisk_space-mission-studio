//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//
// The spacecraft page Power.

#include "pages.h"
#include "spacecraft_tables.h"

#include "form.h"

namespace sms {

void
powerPage(Form& form, const PageContext&)
{
    form.plain();
    form.slot("simulation_mode"); // why the page is off while only the orbit is simulated

    form.optional("power",
                  "Power budget (solar panel + battery)",
                  "Checking this ON simulates a real power system for this spacecraft: a solar panel whose generation "
                  "depends on the ACTUAL simulated panel-to-Sun angle and eclipse state each tick (not an estimate), "
                  "feeding a battery that other loads (bus power, and comms power if comms_pointing is configured) "
                  "draw down. Needed for the Mission Dashboard's and Results' battery-charge series to mean anything.");
    form.number("power.panel_area_m2",
                "Panel area [m^2]",
                { 0.001, 10000, 3, 0.1, 1.2 },
                "Total deployed solar panel area. Bigger = more generated power.");
    form.number("power.panel_efficiency",
                "Panel efficiency [-]",
                { 0.001, 1, 4, 0.01, 0.29 },
                "Fraction of incident sunlight actually converted to electrical power (0-1). ~0.28-0.30 is typical for "
                "real triple-junction space-grade solar cells.");
    form.numbers("power.panel_normal_b",
                 "Panel normal (body frame, 3 components)",
                 { -1, 1, 4, 0.1, 0 },
                 { 0, 0, 1 },
                 "Unit vector (in the spacecraft BODY frame) the panel's flat face points along. Generated power "
                 "depends on the real angle between this axis and the actual Sun direction each tick – straight at the "
                 "Sun generates the most power, edge-on generates none. This is also the natural axis for "
                 "Sun-pointing/Sun-safe FSW modes to aim at the Sun.");
    form.number("power.bus_idle_power_w",
                "Bus idle power [W]",
                { 0, 100000, 2, 1, 0 },
                "A constant always-on load (avionics/thermal/ADCS housekeeping) that drains the battery continuously, "
                "day and night, regardless of what the panel is generating.");
    form.number(
        "power.battery_capacity_wh",
        "Battery capacity [W*hr]",
        { 0.001, 1000000, 2, 10, 100 },
        "Total energy the battery can hold. A smaller capacity means the state-of-charge swings faster and further "
        "during each eclipse – watch for it hitting 0% in the Results if this is set too small for the load.");
    form.number("power.battery_initial_soc",
                "Battery initial state of charge [-]",
                { 0, 1, 4, 0.05, 1 },
                "Battery charge level at the epoch, as a fraction of capacity above (1.0 = fully charged, 0.0 = fully "
                "depleted). Only affects the starting point – the simulated charge/discharge cycle afterward is "
                "entirely real generation minus real loads.");

    form.group("Flexible solar arrays",
               "Deployed arrays that flex: their mass and inertia move on a spring-damper hinge and act on the body. "
               "Needs full-attitude mode and an rkf45/rkf78 integrator.",
               "solar_arrays group");
    form.note("Optional: slews and torques make them flex, and with a power budget each generates power facing its own "
              "cell-side normal. See User Manual, chapter 12.");
    form.edit("solar_arrays", {}, new TableEditor(solarArrayTable()));

    form.group("Propellant slosh",
               "Liquid that moves in a tank: a spring-mass or pendulum mode on the body. Needs full-attitude mode and "
               "an rkf45/rkf78 integrator.",
               "slosh group");
    form.note("Optional: thrust, slews and spin make the liquid move and push back on the body. See the model page "
              "Flight software and navigation, Propellant slosh.");
    form.edit("slosh", {}, new TableEditor(sloshTable()));

    QGroupBox* budgets = form.group("Equipment list and power modes", {}, "budgets group");
    form.count("budgets.equipment", "Equipment items");
    form.count("budgets.modes", "System modes");
    form.count("budgets.buses", "Buses");
    form.count("budgets.version", "Section version", {});
    form.hint("Edit the section in the Budgets area (Ctrl+5). The run does not use it.");
    form.finish();
    form.on("budgets", [budgets](const QJsonValue& value) { budgets->setVisible(value.isObject()); });
}

} // namespace sms
