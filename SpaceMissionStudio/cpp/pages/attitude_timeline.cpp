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

#include "attitude_timeline.h"

#include "choice_field.h"
#include "flow_layout.h"
#include "form.h"
#include "marks.h"
#include "measures.h"
#include "number_field.h"

#include <QHBoxLayout>
#include <QScopedValueRollback>

#include <cmath>
#include <utility>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

using Words = std::pair<const char*, const char*>; // in the file, and shown

constexpr Words kStarts[] = {
    { "time", "At a time" },     { "eclipse_entry", "Eclipse entry" }, { "eclipse_exit", "Eclipse exit" },
    { "pass_start", "Pass start" }, { "pass_end", "Pass end" },        { "periapsis", "Periapsis" },
    { "apoapsis", "Apoapsis" },
};
constexpr Words kTargets[] = {
    { "sun", "Sun" },
    { "nadir", "Nadir (central body)" },
    { "velocity", "Velocity" },
    { "orbit_normal", "Orbit normal" },
    { "ground_station", "Ground station" },
    { "body", "Celestial body" },
    { "spacecraft", "Other spacecraft" },
    { "inertial", "Fixed direction (J2000)" },
};

template<std::size_t N>
QString
wordsFor(const Words (&all)[N], const QString& value)
{
    for (const auto& [known, words] : all)
        if (value == QLatin1StringView(known))
            return QString::fromUtf8(words);
    return value;
}

bool
isPass(const QString& start)
{
    return start == u"pass_start" || start == u"pass_end";
}

bool
isNamed(const QString& target)
{
    return target == u"ground_station" || target == u"body" || target == u"spacecraft";
}

/// "+X" for an axis of the frame, else the numbers.
QString
axisText(const QJsonArray& axis)
{
    QStringList numbers;
    for (const QJsonValue& part : axis)
        numbers << QString::number(part.toDouble(), 'g', 6);
    for (int k = 0; k < 3 && axis.size() == 3; ++k)
        if (std::abs(std::abs(axis[k].toDouble()) - 1) < 1e-12 && std::abs(axis[(k + 1) % 3].toDouble()) < 1e-12 &&
            std::abs(axis[(k + 2) % 3].toDouble()) < 1e-12)
            return (axis[k].toDouble() > 0 ? u"+"_s : u"-"_s) + u"XYZ"_s[k];
    return u"["_s + numbers.join(u", "_s) + u"]"_s;
}

QString
targetText(const QJsonValue& target)
{
    const QString kind = target[u"kind"].toString();
    const QString words = wordsFor(kTargets, kind);
    if (isNamed(kind) && !target[u"name"].toString().isEmpty())
        return words + u" "_s + target[u"name"].toString();
    if (kind == u"inertial" && !target[u"vector_n"].toArray().isEmpty())
        return words + u" "_s + axisText(target[u"vector_n"].toArray());
    return words;
}

QString
startText(const QJsonObject& entry)
{
    const QString start = entry[u"start"].toString();
    const QString words = wordsFor(kStarts, start);
    if (start == u"time")
        return u"%1: %2 s"_s.arg(words, QString::number(entry[u"time_s"].toDouble(), 'g', 6));
    if (isPass(start) && !entry[u"ground_station"].toString().isEmpty())
        return words + u": "_s + entry[u"ground_station"].toString();
    return words;
}

QJsonObject
target(const QString& kind, const QJsonValue& name = QJsonValue::Null, const QJsonValue& direction = QJsonValue::Null)
{
    return { { u"kind"_s, kind }, { u"name"_s, name }, { u"vector_n"_s, direction } };
}

/// Nadir, with the orbit normal as the second target: Basilisk's Hill frame, -X at nadir and +Z along the normal.
QJsonObject
entry(const QString& name, bool first)
{
    return { { u"name"_s, name },
             { u"start"_s, first ? u"time"_s : u"eclipse_entry"_s },
             { u"time_s"_s, first ? QJsonValue(0.0) : QJsonValue(QJsonValue::Null) },
             { u"ground_station"_s, QJsonValue::Null },
             { u"primary_axis_b"_s, QJsonArray{ -1, 0, 0 } },
             { u"primary_target"_s, target(u"nadir"_s) },
             { u"secondary_axis_b"_s, QJsonArray{ 0, 0, 1 } },
             { u"secondary_target"_s, target(u"orbit_normal"_s) } };
}

} // namespace

TargetField::TargetField(QString role, QStringList stations, QStringList spacecraft, QWidget* parent)
    : ValueEditor(parent)
    , m_stations(std::move(stations))
    , m_spacecraft(std::move(spacecraft))
    , m_kind(new ChoiceField)
    , m_name(new ChoiceField)
    , m_direction(new QWidget)
{
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    m_kind->setObjectName(u"kind_combo"_s);
    m_kind->setToolTip(u"What the %1 axis points at."_s.arg(role));
    for (const auto& [kind, words] : kTargets)
        if (qstrcmp(kind, "spacecraft") != 0 || !m_spacecraft.isEmpty()) // needs another one
            m_kind->addItem(QString::fromUtf8(words), QString::fromUtf8(kind));
    m_name->setObjectName(u"name_combo"_s);
    m_name->setToolTip(u"The station, body or spacecraft. A body must be tracked (Gravity)."_s);
    auto* names = new QWidget;
    auto* side = new FlowLayout(names);
    for (ChoiceField* field : { m_kind, m_name }) {
        field->setProperty(kTold, true);
        side->addWidget(field);
    }
    all->addWidget(names);

    auto* line = new QHBoxLayout(m_direction);
    line->setContentsMargins(0, 0, 0, 0);
    for (const QChar axis : u"xyz"_s) {
        auto* number = new NumberField(-1e6, 1e6, 0, 4);
        number->setSingleStep(0.1);
        number->setMaximumWidth(kVectorWidth);
        number->setToolTip(u"The direction in the inertial frame (J2000) (%1)"_s.arg(axis));
        number->setProperty(kTold, true);
        line->addWidget(number);
        m_vector << number;
        connect(number, &NumberField::valueChanged, this, [this] {
            if (!m_loading)
                emit edited();
        });
    }
    line->addStretch(1);
    all->addWidget(m_direction);
    connect(m_kind, &QComboBox::currentIndexChanged, this, [this] {
        if (m_loading)
            return;
        {
            const QScopedValueRollback loading(m_loading, true);
            showParts({});
            if (m_vector[0]->value() == 0 && m_vector[1]->value() == 0 && m_vector[2]->value() == 0)
                m_vector[0]->setValue(1);
        }
        emit edited();
    });
    connect(m_name, &QComboBox::currentTextChanged, this, [this] {
        if (!m_loading)
            emit edited();
    });
    setValue(target(u"nadir"_s));
}

// The names for the kind of now; `name` is offered too, and is the one chosen.
void
TargetField::showParts(const QString& name)
{
    const QString kind = m_kind->currentData().toString();
    QStringList names;
    if (kind == u"ground_station")
        names = m_stations;
    else if (kind == u"spacecraft")
        names = m_spacecraft;
    else if (kind == u"body")
        names = { u"moon"_s, u"sun"_s, u"earth"_s, u"mars barycenter"_s, u"venus"_s, u"jupiter barycenter"_s };
    if (!name.isEmpty() && !names.contains(name))
        names.prepend(name);
    m_name->clear();
    m_name->addItems(names);
    m_name->setEditable(kind == u"body");
    if (!name.isEmpty())
        m_name->setCurrentText(name);
    m_name->setVisible(isNamed(kind));
    m_direction->setVisible(kind == u"inertial");
}

void
TargetField::setValue(const QJsonValue& value)
{
    const QScopedValueRollback loading(m_loading, true);
    const QString kind = value[u"kind"].toString(u"nadir"_s);
    if (m_kind->findData(kind) < 0)
        m_kind->addItem(wordsFor(kTargets, kind), kind);
    m_kind->setCurrentIndex(m_kind->findData(kind));
    showParts(value[u"name"].toString());
    for (int k = 0; k < 3; ++k)
        m_vector[k]->setValue(value[u"vector_n"].toArray().at(k).toDouble());
}

QJsonValue
TargetField::value(QString* problem) const
{
    problem->clear();
    const QString kind = m_kind->currentData().toString();
    const QString name = m_name->currentText().trimmed();
    if (isNamed(kind))
        return target(kind, name.isEmpty() ? QJsonValue(QJsonValue::Null) : QJsonValue(name));
    if (kind == u"inertial")
        return target(kind,
                      QJsonValue::Null,
                      QJsonArray{ m_vector[0]->value(), m_vector[1]->value(), m_vector[2]->value() });
    return target(kind);
}

QJsonObject
firstTimelineEntry()
{
    return entry(u"nadir"_s, true);
}

RecordList::Kind
attitudeTimeline(const QStringList& stations, const QStringList& spacecraft)
{
    const auto fields = [stations, spacecraft](Form& form) {
        form.text("name", "Name", "The entry's name, unique in the timeline (the events and plots show it).");
        QList<Choice> starts;
        for (const auto& [start, words] : kStarts)
            starts << Choice{ start, words };
        form.choice("start", "Starts", starts, "When the entry starts: once at a time, or each time the event happens.");
        QWidget* time = form.number("time_s", "Time [s]", { 0, 1e10, 3, 60, 0 }, "Seconds after the start of the run.");
        QList<Choice> passes;
        for (const QString& station : stations)
            passes << Choice{ station, station };
        ChoiceField* station = form.choice(
            "ground_station", "Station", passes, "The ground station whose passes start the entry.");
        const auto axis = [&](const QString& which, const QString& title, const QString& tip, const QList<double>& b) {
            form.numbers(which + "_axis_b", title + " axis (body frame B)", { -1e6, 1e6, 4, 0.1 }, b, tip);
            form.edit(which + "_target", title + " target", new TargetField(which, stations, spacecraft));
        };
        axis("primary", "Primary", "The body axis pointed exactly at the primary target", { -1, 0, 0 });
        axis("secondary",
             "Secondary",
             "The body axis turned as close as it can to the secondary target",
             { 0, 0, 1 });
        form.on("start", [time, station](const QJsonValue& value) {
            const QString start = value.toString(u"time"_s);
            Form::setOffReason(time, start == u"time", u"Off: the entry starts at an event, not at a time."_s);
            Form::setOffReason(station, isPass(start), u"Off: only a pass start or end needs a station."_s);
            if (isPass(start) && station->currentIndex() < 0)
                station->setCurrentIndex(0); // the entry needs one
        });
    };
    return { .headings = { u"Entry"_s, u"Starts"_s, u"Points"_s },
             .row =
                 [](const QJsonObject& entry) {
                     return QStringList{ entry[u"name"].toString(),
                                         startText(entry),
                                         u"%1 at %2; %3 toward %4"_s.arg(axisText(entry[u"primary_axis_b"].toArray()),
                                                                         targetText(entry[u"primary_target"]),
                                                                         axisText(entry[u"secondary_axis_b"].toArray()),
                                                                         targetText(entry[u"secondary_target"])) };
                 },
             .fields = fields,
             .next =
                 [](const RecordList& list) {
                     const QStringList names = list.texts(u"name"_s);
                     qsizetype number = names.size() + 1;
                     while (names.contains(u"entry %1"_s.arg(number)))
                         ++number;
                     return entry(u"entry %1"_s.arg(number), names.isEmpty());
                 },
             .written =
                 [](QJsonObject entry) {
                     const QString start = entry[u"start"].toString();
                     entry[u"name"] = entry[u"name"].toString().trimmed();
                     entry[u"time_s"] =
                         start == u"time" ? QJsonValue(entry[u"time_s"].toDouble()) : QJsonValue(QJsonValue::Null);
                     if (!isPass(start))
                         entry[u"ground_station"] = QJsonValue::Null;
                     return entry;
                 },
             .item = u"entry"_s,
             .ordered = true,
             .orderTip = u"When two start in one step, the lower one wins."_s,
             .keepsOne = true };
}

} // namespace sms
