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
// What a field shows when its value is not taken: a red outline, and the reason under it (gui/feedback.py).

#pragma once

#include <QString>

class QWidget;

namespace sms {

/// Marks `field` and shows `message` under it: under its row in a form, or after it in its box layout. Called again,
/// it changes the message. `warning` marks a value to look at rather than an error.
void showFieldError(QWidget* field, const QString& message, bool warning = false);
/// Undoes showFieldError; safe on any widget.
void clearFieldError(QWidget* field);
/// The message under `field`, or "".
QString fieldErrorText(const QWidget* field);

} // namespace sms
