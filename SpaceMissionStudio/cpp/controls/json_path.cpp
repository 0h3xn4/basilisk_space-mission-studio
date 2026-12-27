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
#include "json_path.h"

#include <QJsonArray>
#include <QStringList>

namespace sms {

namespace {

// "a.b[2].c" as "a", "b", "[2]", "c".
QStringList
partsOf(const QString& path)
{
    QString marked = path;
    return marked.replace(u'[', QStringLiteral(".[")).split(u'.', Qt::SkipEmptyParts);
}

qsizetype
indexOf(const QString& part) // -1 for a name
{
    return part.startsWith(u'[') ? part.mid(1, part.size() - 2).toLongLong() : -1;
}

QJsonValue
with(const QJsonValue& holder, const QStringList& parts, qsizetype at, const QJsonValue& value)
{
    if (at == parts.size())
        return value;
    const qsizetype index = indexOf(parts[at]);
    if (index < 0) {
        QJsonObject record = holder.toObject();
        record[parts[at]] = with(record.value(parts[at]), parts, at + 1, value);
        return record;
    }
    QJsonArray list = holder.toArray();
    while (list.size() <= index)
        list.append(QJsonValue());
    list[index] = with(list.at(index), parts, at + 1, value);
    return list;
}

} // namespace

QJsonValue
valueAt(const QJsonValue& record, const QString& path)
{
    QJsonValue value = record;
    for (const QString& part : partsOf(path)) {
        const qsizetype index = indexOf(part);
        value = index < 0 ? value.toObject().value(part) : value.toArray().at(index);
    }
    return value;
}

void
setValueAt(QJsonObject& record, const QString& path, const QJsonValue& value)
{
    record = with(record, partsOf(path), 0, value).toObject();
}

} // namespace sms
