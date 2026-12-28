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
// What edits one value of the record that is more than a number or a text: a list, a target.
// The page of two spacecraft that are joined at their ports.

#include "pages.h"

#include "choice_field.h"
#include "form.h"
#include "number_field.h"

#include <QCheckBox>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

/// The port of one spacecraft: a place and two directions.
void
port(Form& form, const QString& side)
{
    form.numbers(QString("port_%1_b_m").arg(side),
                 QString("Port %1 position [m]").arg(side),
                 { -1000, 1000, 4, 0.1 },
                 { side == "1" ? 1.0 : -1.0, 0, 0 },
                 QString("Where the port is, in the body frame of spacecraft %1 [m].").arg(side));
    form.numbers(
        QString("axis_%1_b").arg(side),
        QString("Port %1 axis").arg(side),
        { -1, 1, 4, 0.1 },
        { side == "1" ? 1.0 : -1.0, 0, 0 },
        QString("The direction out of the port, in the body frame of spacecraft %1. Joined, the two axes point at each "
                "other.")
            .arg(side));
    form.numbers(QString("up_%1_b").arg(side),
                 QString("Port %1 up").arg(side),
                 { -1, 1, 4, 0.1 },
                 { 0, 0, 1 },
                 QString("A direction across the axis, in the body frame of spacecraft %1. Joined, the two up "
                         "directions agree.")
                     .arg(side));
}

} // namespace

void
dockingPage(Form& form, const PageContext& context)
{
    // Two columns, so the form fits a small screen.
    form.column();
    form.text("name", "Name", "The docking's name: its plots and series are docking.<name>.joined, .gap, .force, ...");
    form.name("spacecraft_1",
              "Spacecraft 1",
              context.otherSpacecraft,
              {},
              "The spacecraft that keeps its own orbit and attitude.");
    form.name("spacecraft_2",
              "Spacecraft 2",
              context.otherSpacecraft,
              {},
              "The spacecraft on the port of spacecraft 1. Joined from the start, it gets its orbit, attitude and rate "
              "from spacecraft 1.");
    form.check("starts_docked",
               "Joined at the start of the run",
               "On: the run starts with spacecraft 2 on the port of spacecraft 1. Off: the ports join during the run, "
               "once, when they are near enough to each other.",
               true);
    NumberField* distance = form.number("capture_distance_m",
                                        "Capture distance [m]",
                                        { 0.0001, 10, 4, 0.01, 0.05 },
                                        "The ports join when they are not farther apart than this. A larger distance "
                                        "gives a larger jerk at the capture.");
    NumberField* angle = form.number("capture_angle_deg",
                                     "Capture angle [deg]",
                                     { 0.001, 90, 3, 1, 5 },
                                     "The ports join when the attitude is not farther than this from the joined one.");
    form.on("starts_docked", [distance, angle](const QJsonValue& starts) {
        for (NumberField* field : { distance, angle })
            Form::setOffReason(field, !starts.toBool(), "Off: the two are joined from the start of the run.");
    });
    form.number("frequency_hz",
                "Port frequency [Hz]",
                { 0.0001, 100, 4, 0.1, 0.1 },
                "The lowest natural frequency of the joined pair on the stiffness of the port. A higher one holds the "
                "ports closer together and needs a smaller dynamics step.");
    form.number("damping_ratio",
                "Damping ratio [-]",
                { 0, 10, 4, 0.1, 0.1 },
                "The damping of the port's stiffness: 0 rings on, 1 is critical.");

    form.column();
    port(form, "1");
    port(form, "2");
    form.optionalNumber("release_at_s",
                        "Separate during the run",
                        "Separation time [s]",
                        { 0, 1e9, 3, 60 },
                        "From the start of the run.");
    form.numberWhile(qobject_cast<QCheckBox*>(form.field("release_at_s?")),
                     "separation_speed_m_s",
                     "Separation speed [m/s]",
                     { .minimum = 0, .maximum = 100, .decimals = 4, .step = 0.1, .none = 0 },
                     "The speed that the push gives the two centers of mass relative to each other. 0: the port only "
                     "lets go.");
}

} // namespace sms
