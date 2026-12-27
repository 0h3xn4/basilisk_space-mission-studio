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
// The choice of a model that is a parameter of the project's configuration, on the page that uses it.

#pragma once

#include <QJsonObject>
#include <QString>

namespace sms {

class ChoiceField;
class Form;

/// `offer`: {"choice": its parameter, "says": what it controls, "models": [{"name", "title", "tip"}]}. The app tells
/// the model in effect as "model <choice>", {"name", "tip", "off": why it can't be chosen, or null, "note"}, and is
/// asked to "choose model" [choice, name].
ChoiceField* modelChoice(Form& form, const QString& label, const QJsonObject& offer);

} // namespace sms
