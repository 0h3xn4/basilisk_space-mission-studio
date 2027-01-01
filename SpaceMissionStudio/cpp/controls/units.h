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
// The units of the forms' fields: how a field shows one, and the value of a number that is typed with a unit of its
// own ("12 mm" in a field in m). The same rules as gui/units.py, which cpp/tests/test_native_controls.py compares.

#pragma once

#include <QString>
#include <QStringList>

#include <optional>
#include <utility>

namespace sms::units {

/// How a field shows `unit` ("" for a dimensionless one), or nothing for a unit that is not known.
std::optional<QString> display(const QString& unit);
/// The suffix of a number field: "" for none, "°" right after the number, " km" after a space.
QString suffix(const QString& unit);
/// ("Name (more)", "unit") for a label "Name [unit] (more)" with a known unit; else the label and no unit.
std::pair<QString, std::optional<QString>> splitLabel(const QString& label);

/// A typed number and the text after it.
struct Typed
{
    QString number;
    QString unit;
};
/// Nothing for a text that does not start with a number.
std::optional<Typed> splitTyped(const QString& text);

/// Why `number` is not read when its comma can mean two things ("6,928" is 6928 with a thousands separator and 6.928
/// with a decimal comma); else an empty text.
QString ambiguousComma(const QString& number);

/// The number in a cell of a table, with a point or a comma as the decimal sign; nothing for a text that is none.
/// The caller asks ambiguousComma() first.
std::optional<double> cellNumber(const QString& text);

/// What a field reads for a number typed with a unit.
struct Converted
{
    double value = 0.0;       ///< in the field's unit
    QString problem;          ///< why the unit is not taken; empty when it is
    bool stillTyping = false; ///< the text may still become a unit that the field takes ("3 f" before "3 ft")
};
Converted convertTyped(const QString& number, const QString& typedUnit, const QString& fieldUnit);

} // namespace sms::units
