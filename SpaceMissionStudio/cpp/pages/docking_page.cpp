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
#include <QJsonArray>
#include <QSignalBlocker>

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

/// What carries port 1: the body, or a segment of an arm or a boom of the spacecraft that is chosen as the first.
void
carrier(Form& form, const QJsonObject& segments)
{
    ChoiceField* field = form.choice(
        "port_1_segment",
        "Port 1 is on",
        { { "", "The body" } },
        "What carries port 1: the body of spacecraft 1, or a segment of its arms and booms, which then catches, holds "
        "and moves spacecraft 2. On a segment, port 1 is given in the body frame with every joint at zero, and a "
        "separation has no push.");
    const auto offer = [&form, field, segments](const QJsonValue&) {
        const QString current = form.record()["port_1_segment"_L1].toString();
        const QSignalBlocker quiet(field);
        field->clear();
        field->addItem("The body", "");
        for (const QJsonValue& name : segments[form.record()["spacecraft_1"_L1].toString()].toArray())
            field->addItem(name.toString(), name.toString());
        if (field->findData(current) < 0)
            field->addItem(current + " (not found in this scenario)", current);
        field->setCurrentIndex(field->findData(current));
    };
    form.on("spacecraft_1", offer);
    form.on("port_1_segment", offer);
}

} // namespace

/// Offers {"segments": {spacecraft: [names]}} beside the names of the spacecraft.
void
dockingPage(Form& form, const PageContext& context)
{
    // Two columns, so the form fits a small screen.
    form.column(1);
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

    form.column(1);
    carrier(form, context.offers["segments"_L1].toObject());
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

    form.optional("approach",
                  "Guided approach",
                  "On: spacecraft 2 flies to the port of spacecraft 1 by itself, with an ideal force in every direction "
                  "and exact knowledge of both. It needs a flight software mode, and the two are not joined at the start. "
                  "Off: only the orbits bring the ports together.");
    form.column(1);
    form.number("approach.start_s",
                "Approach start [s]",
                { 0, 1e7, 3, 60, 0 },
                "From the start of the run. Let spacecraft 1 come to rest in its attitude first: the path is seen "
                "from its port.");
    form.number("approach.standoff_m",
                "Standoff [m]",
                { 0.01, 1000, 3, 1, 5 },
                "From port to port: spacecraft 2 flies to this point in front of the port and waits there.");
    form.number("approach.transfer_speed_m_s",
                "Transfer speed [m/s]",
                { 0.0001, 100, 4, 0.1, 0.1 },
                "The peak of the speed on the way to the standoff point, less where the force does not suffice.");
    form.number("approach.hold_s",
                "Wait [s]",
                { 0, 1e7, 3, 60, 120 },
                "The time at the standoff point, before spacecraft 2 closes in.");
    form.column(1);
    form.number("approach.closing_speed_m_s",
                "Closing speed [m/s]",
                { 0.0001, 10, 4, 0.01, 0.02 },
                "The speed along the axis of the port, up to the moment when the ports join.");
    form.number("approach.frequency_hz",
                "Control frequency [Hz]",
                { 1e-05, 10, 5, 0.01, 0.01 },
                "The natural frequency of the position control, which is critically damped. A higher one holds "
                "the path closer and needs a smaller step of the flight software.");
    form.number("approach.max_force_n",
                "Largest force [N]",
                { 1e-06, 1e5, 6, 1, 1 },
                "The limit of the control force, the same in every direction.");
    form.number("approach.isp_s",
                "Specific impulse [s]",
                { 1, 1e5, 2, 10, 220 },
                "Gives the propellant of the approach. The mass of the spacecraft does not change.");
}

} // namespace sms
