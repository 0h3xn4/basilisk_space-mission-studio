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
#include "field_error.h"

#include <QBoxLayout>
#include <QFormLayout>
#include <QLabel>
#include <QPointer>
#include <QStyle>
#include <QVariant>
#include <QWidget>

#include <optional>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

const char* const kState = "state"; // the style sheet's [state="error"]
const char* const kOwnTip = "sms_tip_before_error";
const char* const kLabel = "sms_error_label";

void
polishAgain(QWidget* widget)
{
    widget->style()->unpolish(widget);
    widget->style()->polish(widget);
}

QLabel*
labelOf(const QWidget* field)
{
    return field->property(kLabel).value<QPointer<QLabel>>();
}

struct Row
{
    QFormLayout* form;
    int row;
};

std::optional<Row>
rowIn(QLayout* layout, QWidget* widget)
{
    if (auto* form = qobject_cast<QFormLayout*>(layout)) {
        int row = -1;
        QFormLayout::ItemRole role{};
        form->getWidgetPosition(widget, &row, &role);
        if (row >= 0)
            return Row{ form, row };
    }
    for (int k = 0; layout && k < layout->count(); ++k)
        if (QLayout* nested = layout->itemAt(k)->layout())
            if (const auto found = rowIn(nested, widget))
                return found;
    return std::nullopt;
}

// The form's row that holds `widget`, or the row's widget that it sits in, up to three parents up.
std::optional<Row>
rowOf(QWidget* widget)
{
    for (int level = 0; level < 4; ++level) {
        QWidget* parent = widget->parentWidget();
        if (!parent)
            return std::nullopt;
        if (const auto found = rowIn(parent->layout(), widget))
            return found;
        widget = parent;
    }
    return std::nullopt;
}

void
mark(QWidget* field, const QString& message, bool warning)
{
    if (field->property(kState).toString().isEmpty())
        field->setProperty(kOwnTip, field->toolTip());
    field->setProperty(kState, warning ? u"warning"_s : u"error"_s);
    field->setToolTip(message);
    polishAgain(field);
}

} // namespace

void
showFieldError(QWidget* field, const QString& message, bool warning)
{
    mark(field, message, warning);
    const QString name = warning ? u"fieldWarning"_s : u"fieldError"_s;
    if (QLabel* label = labelOf(field)) {
        label->setText(message);
        if (label->objectName() != name) {
            label->setObjectName(name);
            polishAgain(label);
        }
        return;
    }
    const auto row = rowOf(field);
    QWidget* parent = field->parentWidget();
    auto* box = parent ? qobject_cast<QBoxLayout*>(parent->layout()) : nullptr;
    const int place = box ? box->indexOf(field) : -1;
    if (!row && place < 0)
        return; // nowhere to put it: the outline and the tooltip still say it
    auto* label = new QLabel(message);
    label->setObjectName(name);
    label->setWordWrap(true);
    if (row)
        row->form->insertRow(row->row + 1, QString(), label);
    else
        box->insertWidget(place + 1, label);
    field->setProperty(kLabel, QVariant::fromValue(QPointer<QLabel>(label)));
}

void
clearFieldError(QWidget* field)
{
    if (!field->property(kState).toString().isEmpty()) {
        field->setProperty(kState, QString());
        field->setToolTip(field->property(kOwnTip).toString());
        field->setProperty(kOwnTip, QVariant());
        polishAgain(field);
    }
    QLabel* label = labelOf(field);
    if (!label)
        return;
    field->setProperty(kLabel, QVariant());
    if (const auto row = rowOf(label))
        row->form->removeRow(row->row); // deletes the label
    else
        delete label;
}

QString
fieldErrorText(const QWidget* field)
{
    const QLabel* label = labelOf(field);
    return label ? label->text() : QString();
}

} // namespace sms
