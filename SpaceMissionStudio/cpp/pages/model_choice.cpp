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
#include "model_choice.h"

#include "choice_field.h"
#include "form.h"
#include "marks.h"

#include <QJsonArray>
#include <QLabel>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

ChoiceField*
modelChoice(Form& form, const QString& label, const QJsonObject& offer)
{
    const QString choice = offer["choice"_L1].toString();
    auto* field = new ChoiceField;
    field->setProperty(kTold, true);
    field->setAccessibleName(offer["says"_L1].toString());
    for (const QJsonValue& model : offer["models"_L1].toArray()) {
        field->addItem(model["title"_L1].toString(), model["name"_L1].toString());
        field->setItemData(field->count() - 1, model["tip"_L1].toString(), Qt::ToolTipRole);
    }
    auto* note = Form::quiet(new QLabel);
    note->setWordWrap(true);
    auto* place = new QWidget;
    auto* lines = new QVBoxLayout(place);
    lines->setContentsMargins(0, 0, 0, 0);
    lines->addWidget(field);
    lines->addWidget(note);
    form.row(label, place);
    form.give("model " + choice, field);
    form.give("model " + choice + " note", note);
    QObject::connect(field, &QComboBox::activated, &form, [&form, field, choice] {
        form.ask("choose model", QJsonArray{ choice, field->currentData().toString() });
    });
    form.hear("model " + choice, [field, note](const QJsonValue& now) {
        field->setCurrentIndex(std::max(0, field->findData(now["name"_L1].toString())));
        Form::setOwnTip(field, now["tip"_L1].toString());
        Form::setOffReason(field, now["off"_L1].isNull(), now["off"_L1].toString());
        note->setText(now["note"_L1].toString());
    });
    return field;
}

} // namespace sms
