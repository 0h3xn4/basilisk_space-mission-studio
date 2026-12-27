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
// Plotly's texts under the pointer: "%{x:.3f}" stands for a number in a d3 format.
#pragma once

#include <QString>

#include <functional>

namespace sms {

/// `value` in a d3 format: "", ".4g", ",.2f", "d", ".1%". A dash for what is no number.
QString formatted(double value, const QString& format);

/// `text` without its `<extra>` part and with `value(name, format)` for each %{name:format}.
QString filled(const QString& text, const std::function<QString(const QString& name, const QString& format)>& value);

} // namespace sms
