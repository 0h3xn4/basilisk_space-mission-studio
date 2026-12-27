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
#include "template_text.h"

#include <QLocale>
#include <QRegularExpression>

#include <cmath>

namespace sms {

QString
formatted(double value, const QString& format)
{
    if (!std::isfinite(value)) {
        return QStringLiteral("–");
    }
    static const QLocale numbers(QLocale::English, QLocale::UnitedStates);
    static const QRegularExpression shape(QStringLiteral("^(,?)(?:\\.(\\d+))?([efgd%]?)$"));
    const auto match = shape.match(format);
    if (format.isEmpty() || !match.hasMatch()) {
        return numbers.toString(value, 'g', 6).remove(u',');
    }
    const QString digits = match.captured(2);
    const QString letter = match.captured(3).isEmpty() ? QStringLiteral("g") : match.captured(3);
    const char kind = letter[0].toLatin1();
    QString text;
    if (kind == 'd') {
        text = numbers.toString(value, 'f', 0);
    } else if (kind == '%') {
        text = numbers.toString(100.0 * value, 'f', digits.isEmpty() ? 6 : digits.toInt()) + u'%';
    } else {
        text = numbers.toString(value, kind, digits.isEmpty() ? 6 : digits.toInt());
    }
    return match.captured(1).isEmpty() ? text.remove(u',') : text;
}

QString
filled(const QString& text, const std::function<QString(const QString& name, const QString& format)>& value)
{
    static const QRegularExpression field(QStringLiteral("%\\{(\\w+)(?::([^}]*))?\\}"));
    static const QRegularExpression extra(QStringLiteral("<extra>.*</extra>"));
    QString whole = text;
    whole.remove(extra);
    QString out;
    qsizetype end = 0;
    for (const auto& match : field.globalMatch(whole)) {
        out += whole.sliced(end, match.capturedStart() - end) + value(match.captured(1), match.captured(2));
        end = match.capturedEnd();
    }
    return out + whole.sliced(end);
}

} // namespace sms
