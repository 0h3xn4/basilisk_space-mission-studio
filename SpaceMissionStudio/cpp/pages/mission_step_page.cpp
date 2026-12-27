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
#include "pages.h"

#include "choice_field.h"
#include "form.h"
#include "marks.h"
#include "measures.h"

#include <QHBoxLayout>
#include <QJsonArray>
#include <QLabel>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSignalBlocker>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

const Number kAnyNumber{ .minimum = -1e9, .maximum = 1e9, .decimals = 6, .step = 0.1 };
constexpr int kLeastListHeight = 220; // [px]

QStringList
textsOf(const QJsonValue& values)
{
    QStringList texts;
    for (const QJsonValue& value : values.toArray())
        texts << value.toString();
    return texts;
}

QList<Choice>
choicesOf(const QStringList& texts)
{
    QList<Choice> choices;
    for (const QString& text : texts)
        choices << Choice{ text, text };
    return choices;
}

/// The series of a run, each with a tick, and a field that finds them by a part of the name.
class SeriesPicker : public ListEditor
{
  public:
    explicit SeriesPicker(const QStringList& offered);

    void setEntries(const QJsonArray& ticked) override;
    QJsonArray entries(QString* problem) const override;

  private:
    void add(const QString& name, bool ticked, bool known);
    void find();
    void count();

    QStringList m_offered;
    QLabel* m_summary;
    QLineEdit* m_filter;
    QListWidget* m_list;
};

SeriesPicker::SeriesPicker(const QStringList& offered)
    : m_offered(offered)
    , m_summary(new QLabel)
    , m_filter(new QLineEdit)
    , m_list(new QListWidget)
{
    auto* clear = new QPushButton("Clear selection");
    clear->setAutoDefault(false);
    m_summary->setObjectName("summary");
    m_filter->setObjectName("filter");
    clear->setObjectName("clear");
    m_list->setObjectName("list");
    m_filter->setPlaceholderText("Filter, e.g. sat-1 or battery");
    m_filter->setClearButtonEnabled(true);
    m_filter->setProperty(kTold, true);
    m_list->setProperty(kTold, true);
    m_list->setMinimumHeight(kLeastListHeight);
    if (offered.isEmpty())
        m_list->setToolTip("Add spacecraft to the scenario to list their series here.");
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->addWidget(m_summary);
    auto* line = new QHBoxLayout;
    line->addWidget(m_filter, 1);
    line->addWidget(clear);
    all->addLayout(line);
    all->addWidget(m_list, 1);
    connect(m_filter, &QLineEdit::textChanged, this, [this] { find(); });
    connect(clear, &QPushButton::clicked, this, [this] {
        setEntries({});
        emit edited();
    });
    connect(m_list, &QListWidget::itemChanged, this, [this] {
        count();
        emit edited();
    });
}

void
SeriesPicker::add(const QString& name, bool ticked, bool known)
{
    auto* item = new QListWidgetItem(known ? name : name + "  (not produced by this scenario)", m_list);
    item->setData(Qt::UserRole, name);
    item->setFlags(item->flags() | Qt::ItemIsUserCheckable);
    item->setCheckState(ticked ? Qt::Checked : Qt::Unchecked);
    if (!known)
        item->setToolTip("This scenario does not produce this series, so the run would stop here. Untick it, or rename "
                         "the spacecraft/device it refers to.");
}

void
SeriesPicker::setEntries(const QJsonArray& ticked)
{
    const QSignalBlocker quiet(m_list);
    if (m_list->count() == 0)
        for (const QString& name : m_offered)
            add(name, false, true);
    QStringList listed;
    for (int row = 0; row < m_list->count(); ++row) {
        QListWidgetItem* item = m_list->item(row);
        listed << item->data(Qt::UserRole).toString();
        item->setCheckState(ticked.contains(listed.last()) ? Qt::Checked : Qt::Unchecked);
    }
    for (const QJsonValue& name : ticked)
        if (!listed.contains(name.toString()))
            add(name.toString(), true, false);
    find();
    count();
}

QJsonArray
SeriesPicker::entries(QString*) const
{
    QJsonArray ticked;
    for (int row = 0; row < m_list->count(); ++row)
        if (m_list->item(row)->checkState() == Qt::Checked)
            ticked << m_list->item(row)->data(Qt::UserRole).toString();
    return ticked;
}

void
SeriesPicker::find()
{
    const QString part = m_filter->text().trimmed();
    for (int row = 0; row < m_list->count(); ++row)
        m_list->item(row)->setHidden(!m_list->item(row)->text().contains(part, Qt::CaseInsensitive));
}

void
SeriesPicker::count()
{
    const qsizetype ticked = entries(nullptr).size();
    m_summary->setText(ticked == 0   ? "Nothing ticked: every series is snapshotted."
                       : ticked == 1 ? "1 series ticked."
                                     : QString("%1 series ticked.").arg(ticked));
}

class ScriptEditor : public ValueEditor
{
  public:
    ScriptEditor()
        : m_code(new QPlainTextEdit)
    {
        auto* all = new QVBoxLayout(this);
        all->setContentsMargins(0, 0, 0, 0);
        all->addWidget(m_code);
        m_code->setObjectName("code");
        m_code->setTabChangesFocus(true);
        m_code->setProperty("role", "mono");
        m_code->setProperty(kTold, true);
        connect(m_code, &QPlainTextEdit::textChanged, this, &ValueEditor::edited);
    }

    void
    setValue(const QJsonValue& value) override
    {
        const QSignalBlocker quiet(m_code);
        if (value.toString() != m_code->toPlainText())
            m_code->setPlainText(value.toString());
    }

    QJsonValue
    value(QString*) const override
    {
        return m_code->toPlainText();
    }

  private:
    QPlainTextEdit* m_code;
};

void
propagate(Form& form, const PageContext& context)
{
    form.choice("params.stop_condition",
                "Stop condition",
                choicesOf({ "duration", "epoch", "event" }),
                "When this propagate step stops and moves on to the next command:\n"
                "duration: after a fixed number of days (below).\n"
                "epoch: at a specific calendar date/time (below).\n"
                "event: as soon as a chosen spacecraft event happens (periapsis, apoapsis, or the start or end of the "
                "next pass over a ground station) – below.");
    form.number("params.duration_days",
                "Duration [days]",
                { .minimum = 1e-6, .maximum = 1e6, .decimals = 6, .initial = 1 });
    form.text("params.stop_epoch_utc", "Stop epoch (UTC)")
        ->setPlaceholderText("ISO 8601 UTC, e.g. 2030-01-05T00:00:00");
    form.choice("params.event_kind",
                "Event",
                choicesOf({ "periapsis", "apoapsis", "pass_start", "pass_end" }),
                "periapsis: stop at the next closest approach to the central body.\n"
                "apoapsis: stop at the next farthest point from the central body.\n"
                "pass_start: stop when the next pass over the ground station below begins.\n"
                "pass_end: stop when the current (or next) pass over that station ends.");
    form.name("params.spacecraft", "Spacecraft", choicesOf(context.otherSpacecraft));
    form.name("params.ground_station",
              "Ground station",
              choicesOf(context.groundStations),
              "The ground station whose pass ends this propagate.");
    const auto show = [&form](const QJsonValue&) {
        const QJsonObject params = form.record()["params"_L1].toObject();
        const QString stop = params["stop_condition"_L1].toString();
        const bool event = stop == "event"_L1;
        form.setRowVisible("params.duration_days", stop == "duration"_L1);
        form.setRowVisible("params.stop_epoch_utc", stop == "epoch"_L1);
        form.setRowVisible("params.event_kind", event);
        form.setRowVisible("params.spacecraft", event);
        form.setRowVisible("params.ground_station", event && params["event_kind"_L1].toString().startsWith("pass_"_L1));
    };
    form.on("params.stop_condition", show);
    form.on("params.event_kind", show);
}

void
maneuver(Form& form, const PageContext& context)
{
    form.name("params.spacecraft", "Spacecraft", choicesOf(context.otherSpacecraft));
    form.numbers("params.delta_v_m_s",
                 "Delta-V [m/s]",
                 kAnyNumber,
                 { 0, 0, 0 },
                 "An INSTANTANEOUS velocity change applied the moment this command runs (an idealized impulsive burn – "
                 "no finite burn duration or propellant/thrust-hardware modeling), in the frame chosen below.");
    form.choice("params.frame",
                "Frame",
                choicesOf({ "inertial", "vnb", "rtn" }),
                "inertial: delta-V applied directly in the N frame.\n"
                "vnb: velocity/normal/binormal orbit frame.\n"
                "rtn: radial/transverse/normal orbit frame.");
}

void
lambertTransfer(Form& form, const PageContext& context)
{
    form.name("params.spacecraft", "Spacecraft", choicesOf(context.otherSpacecraft));
    form.numbers("params.target_position_m", "Target position [m] (EME2000, central body)", kAnyNumber, { 0, 0, 0 });
    form.number("params.time_of_flight_s",
                "Time of flight [s]",
                { 1, 1e9, 1, 60, 3600 },
                "Time from THIS command's own execution until arrival at the target position. The computed delta-V is "
                "applied immediately (like a maneuver command), not at a separately-delayed time.");
    form.number("params.num_revolutions",
                "Number of revolutions",
                { .minimum = 0, .maximum = 20, .decimals = 0, .whole = true });
    form.number("params.max_distance_target_m",
                "Max distance from target [m]",
                { 0.001, 1e9, 3, 1, 1000 },
                "lambertValidator rejects the solution (zero delta-V, no maneuver applied) if its own propagated miss "
                "distance at arrival exceeds this.");
    form.number("params.min_orbit_radius_m",
                "Min orbit radius [m]",
                { 0, 1e12, 1 },
                "lambertValidator rejects the solution if the transfer trajectory dips below this radius from the "
                "central body. 0 disables the check – set it to the central body's own radius to avoid a transfer that "
                "clips the surface.");
}

/// The record has the three parts of the target, and the value once as a number and once as the name of a system mode.
void
assignment(Form& form, const PageContext& context)
{
    form.name("params.spacecraft", "Spacecraft", choicesOf(context.otherSpacecraft));
    QList<Choice> controllers = choicesOf({ "station_keeping", "phasing_keeping", "constant_thrust" });
    controllers << Choice{ "power", "power", "The system mode of the power budget the spacecraft is in" };
    form.choice("params.controller", "Controller", controllers);
    form.choice("params.parameter", "Parameter", {});
    NumberField* value = form.number("params.value", "New value", { .minimum = -1e9, .maximum = 1e9, .decimals = 6 });
    form.choice("params.mode", "System mode", {});
    for (const char* part : { "params.spacecraft", "params.controller", "params.parameter" })
        form.field(part)->setProperty(kPath, "params.target");
    form.field("params.mode")->setProperty(kPath, "params.value");
    form.on("params.controller", [&form](const QJsonValue& controller) {
        const bool power = controller.toString() == "power"_L1;
        form.offer("params.parameter", choicesOf(power ? QStringList{ "mode" } : QStringList{ "thrust_n", "isp_s" }));
    });
    // The step's own mode is offered always, whatever the spacecraft has.
    form.on("params.spacecraft",
            [&form, modes = context.offers["powerModes"_L1].toObject(), own = context.offers["ownMode"_L1].toString()](
                const QJsonValue& spacecraft) {
                QStringList offered = textsOf(modes[spacecraft.toString()]);
                if (!own.isEmpty() && !offered.contains(own))
                    offered << own;
                form.offer("params.mode", choicesOf(offered));
            });
    form.on("params.parameter", [&form, value](const QJsonValue& parameter) {
        const bool mode = parameter.toString() == "mode"_L1;
        form.setRowVisible("params.mode", mode);
        form.setRowVisible("params.value", !mode);
        value->setUnit(parameter.toString() == "thrust_n"_L1 ? "N" : "s");
    });
    form.hint("Changes a controller setting mid-mission. Specific impulse changes the propellant used, not the force. "
              "“power” sets the system mode (Power modes).");
}

void
condition(Form& form, const PageContext&)
{
    form.note("A condition, e.g.  spacecraft['sat-1']['altitude_m'] < 400000\n"
              "Available: t_s (mission time, s), duration_days and, per spacecraft, r_BN_N, v_BN_N, altitude_m, "
              "mass_kg. Allowed: numbers, names, [ ] indexing, arithmetic, comparisons, and/or/not.");
    form.text("params.condition", {});
}

void
scriptBlock(Form& form, const PageContext&)
{
    form.note("Python code, run without a sandbox. Only run scripts you trust: Run asks before it runs them.");
    form.edit("params.code", {}, new ScriptEditor);
}

void
report(Form& form, const PageContext& context)
{
    form.edit("params.series", {}, new SeriesPicker(textsOf(context.offers["series"_L1])));
}

constexpr std::pair<const char*, void (*)(Form&, const PageContext&)> kKinds[] = {
    { "propagate", propagate },     { "maneuver", maneuver }, { "lambert_transfer", lambertTransfer },
    { "assignment", assignment },   { "report", report },     { "if", condition },
    { "while", condition },         { "script_block", scriptBlock },
};

} // namespace

/// Offers {"kind", "series": [...], "powerModes": {spacecraft: [...]}, "ownMode"} beside the names of the scenario.
void
missionStepPage(Form& form, const PageContext& context)
{
    form.text("label", "Label")->setPlaceholderText("optional, e.g. 'Prop to periapsis'");
    for (const auto& [kind, fill] : kKinds)
        if (context.offers["kind"_L1] == QLatin1String(kind))
            fill(form, context);
    if (form.field("params.series") == nullptr && form.field("params.code") == nullptr) // these two take all the room
        form.finish();
}

} // namespace sms
