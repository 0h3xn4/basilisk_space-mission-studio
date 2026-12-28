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
// The page of a contact study: two spacecraft that touch at their ports, or one that touches ground.

#include "pages.h"

#include "choice_field.h"
#include "form.h"
#include "number_field.h"
#include "value_editor.h"

#include <QCheckBox>
#include <QHBoxLayout>
#include <QLineEdit>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

/// A list of names, typed with commas between them.
class NamesLine : public ListEditor
{
  public:
    explicit NamesLine(const QString& placeholder)
    {
        auto* row = new QHBoxLayout(this);
        row->setContentsMargins(0, 0, 0, 0);
        m_line = new QLineEdit;
        m_line->setPlaceholderText(placeholder);
        row->addWidget(m_line);
        connect(m_line, &QLineEdit::textEdited, this, &ValueEditor::edited);
        connect(m_line, &QLineEdit::textChanged, this, [this] {
            if (!m_shows)
                emit edited();
        });
    }

    QLineEdit*
    line() const
    {
        return m_line;
    }

    void
    setEntries(const QJsonArray& names) override
    {
        QStringList texts;
        for (const QJsonValue& name : names)
            texts << name.toString();
        m_shows = true;
        m_line->setText(texts.join(u", "_s));
        m_shows = false;
    }

    QJsonArray
    entries(QString*) const override
    {
        QJsonArray names;
        for (const QString& name : m_line->text().split(u',')) {
            if (!name.trimmed().isEmpty())
                names << name.trimmed();
        }
        return names;
    }

  private:
    QLineEdit* m_line;
    bool m_shows = false;
};

/// The fields that count only over ground, or only at the ports of a docking.
struct Which
{
    QList<QWidget*> ground;
    QList<QWidget*> ports;
};

void
bodies(Form& form, const PageContext& context, Which& which)
{
    form.text("name", "Name", "The name of the study, for the command line and its files.");
    QList<Choice> touches{ { QString(), "Flat ground" } };
    for (const QJsonValue& name : context.offers["dockings"_L1].toArray())
        touches << Choice{ name, "Ports of " + name.toString() };
    form.name("docking",
              "Touches",
              touches,
              "The docking whose two spacecraft touch at their ports, or flat ground under one spacecraft.");
    QList<Choice> spacecraft{ { QString(), "Choose a spacecraft" } };
    for (const QString& name : context.otherSpacecraft)
        spacecraft << Choice{ name, name };
    which.ground << form.name(
        "spacecraft", "Spacecraft", spacecraft, "The spacecraft that comes down on the ground.");
    for (const QString& side : { u"1"_s, u"2"_s }) {
        auto* parts = new NamesLine("All parts");
        const QString tip = QString("The names of the parts of spacecraft %1's 3D model that can touch, with commas "
                                    "between them. Empty: all of them.")
                                .arg(side);
        form.edit("parts_" + side, "Parts of " + side, parts, { .tip = tip });
        parts->line()->setToolTip(tip);
        if (side == u"2")
            which.ports << parts->line();
    }
    for (NumberField* field : form.numbers("down_b",
                                           "Side to the ground",
                                           { -1, 1, 4, 0.1 },
                                           { 0, 0, -1 },
                                           "The direction in the body frame that points to the ground."))
        which.ground << field;
    which.ground << form.number(
        "gravity_m_s2",
        "Gravity [m/s²]",
        { 0, 100, 6, 0.1 },
        "The gravity at the ground: 1.62 on the Moon, 3.7 on Mars, about 1e-4 on a small asteroid.");
    which.ground << form.number(
        "slope_deg", "Slope [deg]", { 0, 80, 2, 1 }, "The angle of the ground against the level.");
    which.ports << form.check("latch",
                              "The ports join when they are near enough",
                              "On: within the capture distance and angle of the docking, a latch with its frequency "
                              "holds the ports. Off: the two only bounce.",
                              true);
    form.number("duration_s", "Duration [s]", { 0.1, 3600, 2, 10, 30 }, "How long the study runs.");
}

void
start(Form& form)
{
    form.number("distance_m",
                "Start distance [m]",
                { 0, 100, 4, 0.1, 0.1 },
                "From port to port along the way out of port 1. Over ground, from the lowest point to the ground.");
    form.numbers("offset_m",
                 "Offset [m]",
                 { -100, 100, 4, 0.01 },
                 { 0, 0 },
                 "Port 2 beside the axis of port 1: along its up direction, then across both.");
    form.number("closing_speed_m_s",
                "Closing speed [m/s]",
                { 0, 100, 4, 0.01, 0.05 },
                "How fast the ports come together, or the spacecraft comes down.");
    form.numbers("lateral_speed_m_s",
                 "Speed to the side [m/s]",
                 { -100, 100, 4, 0.01 },
                 { 0, 0 },
                 "In the two directions of the offset.");
    form.numbers("tilt_deg",
                 "Tilt [deg]",
                 { -360, 360, 3, 1 },
                 { 0, 0, 0 },
                 "From the joined attitude, about the way out of the port, its up direction and the third one.");
    form.numbers("rate_deg_s",
                 "Rate [deg/s]",
                 { -36000, 36000, 4, 0.1 },
                 { 0, 0, 0 },
                 "The turn of spacecraft 2, about the same three directions.");
    form.number("stiffness_n_m",
                "Stiffness [N/m]",
                { 1, 1e10, 1, 10000, 1e5 },
                "The stiffness of the two bodies against each other. A higher one gives a shorter touch with more "
                "force, and takes more steps.");
    form.number("restitution",
                "Restitution [-]",
                { 0.05, 0.99, 3, 0.1, 0.3 },
                "The part of the closing speed that a central touch gives back.");
    form.number("friction", "Friction [-]", { 0, 5, 3, 0.1, 0.2 }, "Coulomb's friction coefficient.");
}

} // namespace

/// Offers {"dockings": [...]} beside the names of the spacecraft.
void
contactPage(Form& form, const PageContext& context)
{
    // Two columns, so the form fits a small screen.
    Which which;
    form.column();
    bodies(form, context, which);
    form.column();
    start(form);
    form.on("docking", [which](const QJsonValue& docking) {
        const bool ground = docking.toString().isEmpty();
        for (QWidget* field : which.ground)
            Form::setOffReason(field, ground, "Off: only for a spacecraft over ground.");
        for (QWidget* field : which.ports)
            Form::setOffReason(field, !ground, "Off: only for two spacecraft at the ports of a docking.");
    });
}

} // namespace sms
