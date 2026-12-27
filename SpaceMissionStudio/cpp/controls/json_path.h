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
// Values in a record by their path, written as the scenario's messages write it: "rf_link.tx_power_w",
// "center_of_mass_b_m[0]".

#pragma once

#include <QJsonObject>
#include <QJsonValue>
#include <QString>

namespace sms {

/// The value at `path` in `record`; undefined when there is none.
QJsonValue valueAt(const QJsonValue& record, const QString& path);
/// Puts `value` at `path`; a record or a list on the way that is missing is made.
void setValueAt(QJsonObject& record, const QString& path, const QJsonValue& value);

} // namespace sms
