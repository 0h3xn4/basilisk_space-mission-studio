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
#include "pages.h"

#include "form.h"

#include <utility>

namespace sms {

namespace {

constexpr std::pair<const char*, void (*)(Form&, const PageContext&)> kPages[] = {
    { "model.part", modelPartPage },
    { "orbit", orbitPage },
    { "params", paramsPage },
    { "scenario.dispersion", dispersionPage },
    { "scenario.contact", contactPage },
    { "scenario.docking", dockingPage },
    { "scenario.environment", environmentPage },
    { "scenario.ground_station", groundStationPage },
    { "scenario.link", linkPage },
    { "scenario.mission_step", missionStepPage },
    { "scenario.outcome", outcomePage },
    { "scenario.requirement", requirementPage },
    { "scenario.solve_goal", solveGoalPage },
    { "scenario.solve_variable", solveVariablePage },
    { "scenario.sweep_variable", sweepVariablePage },
    { "spacecraft.attitude", attitudePage },
    { "spacecraft.communications", communicationsPage },
    { "spacecraft.devices", devicesPage },
    { "spacecraft.mass", massPage },
    { "spacecraft.navigation", navigationPage },
    { "spacecraft.power", powerPage },
    { "spacecraft.propulsion", propulsionPage },
};

} // namespace

Form*
newPage(const QString& name, const PageContext& context)
{
    for (const auto& [known, fill] : kPages) {
        if (name == known) {
            auto* form = new Form;
            fill(*form, context);
            return form;
        }
    }
    return nullptr;
}

QStringList
pageNames()
{
    QStringList names;
    for (const auto& [name, fill] : kPages)
        names << name;
    return names;
}

} // namespace sms
