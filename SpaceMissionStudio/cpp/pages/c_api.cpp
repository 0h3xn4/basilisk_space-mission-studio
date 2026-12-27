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
#include "sms_pages.h"

#include "form.h"
#include "number_list.h"
#include "pages.h"
#include "units.h"

#include <QJsonArray>
#include <QJsonDocument>

using namespace Qt::Literals::StringLiterals;

namespace {

sms::Form*
formOf(void* page)
{
    return qobject_cast<sms::Form*>(static_cast<QWidget*>(page));
}

const char*
kept(const QByteArray& text)
{
    static QByteArray last;
    last = text;
    return last.constData();
}

QStringList
textsOf(const QJsonValue& list)
{
    QStringList texts;
    for (const QJsonValue& one : list.toArray())
        texts << one.toString();
    return texts;
}

} // namespace

int
sms_pages_abi(void)
{
    return 1;
}

const char*
sms_pages_qt(void)
{
    return QT_VERSION_STR;
}

void*
sms_pages_new(const char* name, const char* context, sms_pages_edited edited, sms_pages_asked asked)
{
    const QJsonObject offers = QJsonDocument::fromJson(context).object();
    sms::Form* form =
        sms::newPage(QString::fromUtf8(name),
                     { textsOf(offers["otherSpacecraft"_L1]), textsOf(offers["groundStations"_L1]), offers });
    if (form == nullptr)
        return nullptr;
    auto* page = static_cast<QWidget*>(form);
    const auto with = [page](void (*call)(void*, const char*, const char*)) {
        return [page, call](const QString& name, const QJsonValue& value) {
            call(page, name.toUtf8().constData(), QJsonDocument(QJsonArray{ value }).toJson(QJsonDocument::Compact));
        };
    };
    if (edited != nullptr)
        QObject::connect(form, &sms::Form::edited, form, with(edited));
    if (asked != nullptr)
        QObject::connect(form, &sms::Form::asked, form, with(asked));
    return page;
}

int
sms_pages_load(void* page, const char* record)
{
    const QJsonDocument read = QJsonDocument::fromJson(record);
    if (!read.isObject())
        return 0;
    formOf(page)->load(read.object());
    return 1;
}

void
sms_pages_set(void* page, const char* path, const char* value)
{
    formOf(page)->set(QString::fromUtf8(path), QJsonDocument::fromJson(value).array().at(0));
}

void
sms_pages_fill(void* page, const char* path, const char* value)
{
    formOf(page)->fill(QString::fromUtf8(path), QJsonDocument::fromJson(value).array().at(0));
}

const char*
sms_pages_record(void* page)
{
    return kept(QJsonDocument(formOf(page)->record()).toJson(QJsonDocument::Compact));
}

const char*
sms_pages_fields(void* page)
{
    const sms::Form* form = formOf(page);
    QJsonObject fields;
    for (const QString& path : form->paths())
        fields.insert(path, QString::number(reinterpret_cast<quintptr>(form->field(path))));
    return kept(QJsonDocument(fields).toJson(QJsonDocument::Compact));
}

void
sms_pages_tell(void* page, const char* values)
{
    formOf(page)->tell(QJsonDocument::fromJson(values).object());
}

void
sms_pages_put(void* page, const char* path, void* widget)
{
    formOf(page)->put(QString::fromUtf8(path), static_cast<QWidget*>(widget));
}

const char*
sms_pages_entries(void* list)
{
    const auto* editor = dynamic_cast<sms::ListEditor*>(static_cast<QWidget*>(list));
    if (editor == nullptr)
        return "{}";
    QString problem;
    QJsonObject answer{ { "entries"_L1, editor->entries(&problem) } };
    if (!problem.isEmpty())
        answer = { { "problem"_L1, problem } };
    if (const auto* numbers = dynamic_cast<const sms::NumberList*>(editor)) {
        QJsonArray fields;
        for (const sms::NumberField* field : numbers->fields())
            fields << QString::number(reinterpret_cast<quintptr>(field));
        answer["names"_L1] = QJsonArray::fromStringList(numbers->names());
        answer["fields"_L1] = fields;
    }
    return kept(QJsonDocument(answer).toJson(QJsonDocument::Compact));
}

void
sms_pages_names(void* list, const char* names)
{
    if (auto* numbers = qobject_cast<sms::NumberList*>(static_cast<QWidget*>(list)))
        numbers->setNames(textsOf(QJsonDocument::fromJson(names).array()));
}

void
sms_pages_number_font(const void* font)
{
    sms::NumberField::setNumberFont(*static_cast<const QFont*>(font));
}

void
sms_pages_range(void* field, double minimum, double maximum)
{
    if (auto* number = qobject_cast<sms::NumberField*>(static_cast<QWidget*>(field)))
        number->setRange(minimum, maximum);
}

const char*
sms_pages_convert(const char* number, const char* unit, const char* field_unit)
{
    const sms::units::Converted read =
        sms::units::convertTyped(QString::fromUtf8(number), QString::fromUtf8(unit), QString::fromUtf8(field_unit));
    const QJsonObject answer =
        read.problem.isEmpty() ? QJsonObject{ { u"value"_s, read.value } }
                               : QJsonObject{ { u"problem"_s, read.problem }, { u"stillTyping"_s, read.stillTyping } };
    return kept(QJsonDocument(answer).toJson(QJsonDocument::Compact));
}
