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
// The pages of the scenario and of its parts, by name.

#pragma once

#include <QJsonObject>
#include <QString>
#include <QStringList>

namespace sms {

class Form;

/// What a page offers beside the record that it shows.
struct PageContext
{
    QStringList otherSpacecraft;
    QStringList groundStations;
    QJsonObject offers; ///< all of it, as the caller gives it
};

/// A new page, empty until its record is loaded; nullptr where no page has the name.
Form* newPage(const QString& name, const PageContext& context);
QStringList pageNames();

void attitudePage(Form& form, const PageContext& context);
void communicationsPage(Form& form, const PageContext& context);
void contactPage(Form& form, const PageContext& context);
void devicesPage(Form& form, const PageContext& context);
void dispersionPage(Form& form, const PageContext& context);
void dockingPage(Form& form, const PageContext& context);
void environmentPage(Form& form, const PageContext& context);
void groundStationPage(Form& form, const PageContext& context);
void linkPage(Form& form, const PageContext& context);
void massPage(Form& form, const PageContext& context);
void missionStepPage(Form& form, const PageContext& context);
void modelPartPage(Form& form, const PageContext& context);
void navigationPage(Form& form, const PageContext& context);
void orbitPage(Form& form, const PageContext& context);
void outcomePage(Form& form, const PageContext& context);
void paramsPage(Form& form, const PageContext& context);
void powerPage(Form& form, const PageContext& context);
void propulsionPage(Form& form, const PageContext& context);
void requirementPage(Form& form, const PageContext& context);
void solveGoalPage(Form& form, const PageContext& context);
void solveVariablePage(Form& form, const PageContext& context);
void sweepVariablePage(Form& form, const PageContext& context);

} // namespace sms
