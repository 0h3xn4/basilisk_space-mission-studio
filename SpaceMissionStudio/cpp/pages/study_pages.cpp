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

#include <QJsonArray>
#include <QLabel>
#include <QLineEdit>
#include <QSignalBlocker>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr double kWide = 1e12;

QList<Choice>
namesOf(const QStringList& names)
{
    QList<Choice> choices;
    for (const QString& name : names)
        choices << Choice{ name, name };
    return choices;
}

/// The offer `offers`: a list of {"value", "text"}.
QList<Choice>
choicesOf(const QJsonValue& offers)
{
    QList<Choice> choices;
    for (const QJsonValue& one : offers.toArray())
        choices << Choice{ one["value"_L1], one["text"_L1].toString() };
    return choices;
}

/// The one of the offers `offers` that has `value`.
QJsonValue
offered(const QJsonValue& offers, const QJsonValue& value)
{
    for (const QJsonValue& one : offers.toArray())
        if (one["value"_L1] == value)
            return one;
    return {};
}

/// A text that can be typed, or picked from a list. A text that the list does not have is its first entry, so another
/// one can be picked and this one again.
class SuggestedText : public ValueEditor
{
  public:
    SuggestedText()
        : m_field(new ChoiceField)
    {
        auto* all = new QVBoxLayout(this);
        all->setContentsMargins(0, 0, 0, 0);
        all->addWidget(m_field);
        m_field->setEditable(true);
        m_field->setInsertPolicy(QComboBox::NoInsert);
        m_field->setProperty(kTold, true);
        connect(m_field, &QComboBox::currentTextChanged, this, &ValueEditor::edited);
    }

    void
    offer(const QStringList& texts)
    {
        m_offered = texts;
        show(m_field->currentText());
    }

    void
    setValue(const QJsonValue& value) override
    {
        if (value.toString() != m_field->currentText().trimmed())
            show(value.toString());
    }

    QJsonValue
    value(QString*) const override
    {
        return m_field->currentText().trimmed();
    }

  private:
    void
    show(const QString& text)
    {
        const QSignalBlocker quiet(m_field);
        m_field->clear();
        if (!text.isEmpty() && !m_offered.contains(text))
            m_field->addItem(text);
        m_field->addItems(m_offered);
        m_field->setCurrentIndex(m_field->findText(text));
        if (m_field->currentIndex() < 0)
            m_field->setEditText(text);
    }

    ChoiceField* m_field;
    QStringList m_offered;
};

/// The value that a study changes, one of `offers` ({"value", "text", "owner", "targets"}), and what it belongs to.
void
changedValue(Form& form, const QJsonValue& offers, const QString& valueTip, const QString& targetTip)
{
    // A value says its unit and its frame: "Burn delta-V, first component (in its frame) [m/s]".
    form.choice("value", "Value", choicesOf(offers), valueTip)->setMaximumWidth(2 * kChoiceWidth);
    form.choice("target", "Spacecraft", {}, targetTip);
    form.on("value", [&form, offers](const QJsonValue& value) {
        const QJsonValue one = offered(offers, value);
        form.setLabel("target", one["owner"_L1].toString());
        form.offer("target", choicesOf(one["targets"_L1]));
        form.field("target")->setEnabled(!one["ofTheRun"_L1].toBool());
    });
}

} // namespace

/// Offers {"quantities": [{"value", "text", "kinds", "unit", "says", "owner", "spreadOnly", "start"}],
/// "elements": [{"value", "text"}], "own": {spacecraft: {quantity: its own value}}} beside the names of the spacecraft.
/// The record has what each field holds, also of those that do not apply (form_fields.dispersion_fields).
void
dispersionPage(Form& form, const PageContext& context)
{
    const QJsonValue quantities = context.offers["quantities"_L1];
    form.name("spacecraft", "Spacecraft", namesOf(context.otherSpacecraft));
    form.choice("quantity",
                "Quantity",
                choicesOf(quantities),
                "Which quantity gets randomized, independently, on each Monte Carlo run – e.g. a real uncertainty in "
                "orbit insertion, mass properties, initial attitude or rate, the drag and radiation-pressure "
                "coefficients, the atmospheric density (a scale on the density every spacecraft's drag reads, not a "
                "spacecraft's own), or the execution errors of a spacecraft's burns, thrusters and reaction wheels. "
                "Every other dispersion varies independently alongside it. See User Manual, chapter 11.");
    form.text("target",
              "Attribute",
              "The module attribute each run draws, as <module tag>.<attribute>. Run › Pipeline names the modules and "
              "their attributes.")
        ->setPlaceholderText("sat-1_mrpFeedback.K");
    form.choice("kind",
                "Kind",
                {},
                "The probability distribution each run's random draw is taken from – 'uniform' needs Bounds below "
                "(every value in range equally likely); 'normal' needs Mean/Std deviation below (a bell curve centered "
                "on Mean).");
    const Number any{ .minimum = -1e9, .maximum = 1e9, .decimals = 6 };
    QList<NumberField*> numbers =
        form.numbers("bounds",
                     "Bounds [lo, hi]",
                     any,
                     { 0, 1 },
                     "The [low, high] range each run's uniformly-random draw is taken from, inclusive.");
    numbers << form.number("mean",
                           "Mean",
                           any,
                           "The center of the normal (bell-curve) distribution each run draws from.");
    numbers << form.number("std_deviation",
                           "Std deviation",
                           { .minimum = 0, .maximum = 1e9, .decimals = 6, .initial = 1 },
                           "The spread of the normal distribution – about 68% of runs land within one std deviation of "
                           "the mean, ~95% within two.");
    QLabel* says = form.fact("Units", {}, {}, "units");
    says->setWordWrap(true);
    const QList<Choice> elements = choicesOf(context.offers["elements"_L1]);
    for (const Choice& element : elements)
        form.number("element_spread." + element.value.toString(),
                    element.text,
                    { .minimum = 0, .maximum = 1e6, .decimals = 6 },
                    "Spread around this spacecraft's initial value: 1-sigma for 'normal', half-width for 'uniform'. 0 "
                    "keeps the element as configured. For a near-circular orbit put an along-track spread on the true "
                    "anomaly only.");
    form.number("angle_std_deg",
                "Off-diagonal angle 1-sigma [deg]",
                { .minimum = 0, .maximum = 180, .decimals = 4 },
                "1-sigma of a small random rotation of the inertia tensor, which mixes in off-diagonal "
                "(product-of-inertia) terms. 0 disperses the diagonal only.");
    QLabel* writes = form.fact("Writes", {}, {}, "writes");
    writes->setWordWrap(true);
    writes->setProperty("role", "mono");
    writes->setTextInteractionFlags(Qt::TextSelectableByMouse); // to copy a path
    form.setRowVisible("writes", false);
    form.hear("writes", [&form, writes](const QJsonValue& told) {
        writes->setText(told["text"_L1].toString());
        writes->setToolTip(told["tip"_L1].toString());
        form.setRowVisible("writes", !told.isNull());
    });

    const auto showRows = [&form, quantities, elements](const QJsonValue&) {
        const QJsonValue one = offered(quantities, form.record()["quantity"_L1]);
        const QString owner = one["owner"_L1].toString();
        const bool normal = form.record()["kind"_L1].toString() == "normal"_L1;
        const bool orbit = one["value"_L1].toString() == "orbit_elements"_L1;
        form.setRowVisible("spacecraft", owner == "spacecraft"_L1);
        form.setRowVisible("target", owner == "attribute"_L1);
        form.setRowVisible("bounds[0]", !normal && !orbit);
        form.setRowVisible("mean", normal && !one["spreadOnly"_L1].toBool());
        form.setRowVisible("std_deviation", normal && !orbit);
        for (const Choice& element : elements)
            form.setRowVisible("element_spread." + element.value.toString(), orbit);
        form.setRowVisible("angle_std_deg", one["value"_L1].toString() == "inertia_kg_m2"_L1);
    };
    form.on("quantity", [&form, quantities, numbers, says, showRows](const QJsonValue& quantity) {
        const QJsonValue one = offered(quantities, quantity);
        QList<Choice> kinds;
        for (const QJsonValue& kind : one["kinds"_L1].toArray())
            kinds << Choice{ kind, kind.toString() };
        form.offer("kind", kinds);
        says->setText(one["says"_L1].toString());
        for (NumberField* number : numbers)
            number->setUnit(one["unit"_L1].toString());
        showRows({});
    });
    form.on("kind", showRows);
    // A quantity that the user picks starts at its own value, without a spread.
    QObject::connect(&form, &Form::edited, &form, [&form, quantities, own = context.offers["own"_L1]](const QString& path) {
        if (path != "quantity"_L1)
            return;
        const QJsonObject record = form.record();
        const QJsonValue one = offered(quantities, record["quantity"_L1]);
        const QJsonValue start = one["startsAtOwn"_L1].toBool()
                                     ? own[record["spacecraft"_L1].toString()][record["quantity"_L1].toString()]
                                     : one["start"_L1];
        if (!start.isDouble())
            return;
        form.set("bounds", QJsonArray{ start, start });
        form.set("mean", start);
        form.set("std_deviation", 0);
    });
}

/// Offers {"series": {spacecraft: [...]}, "reductions": [{"value", "text"}]} beside the names of the spacecraft.
void
outcomePage(Form& form, const PageContext& context)
{
    form.text("name",
              "Name",
              "The outcome's name in the Runs table and in a requirement: a letter, then letters, digits and \"_\". Not "
              "the name of a built-in outcome.");
    form.name("spacecraft", "Spacecraft", namesOf(context.otherSpacecraft));
    auto* series = new SuggestedText;
    form.edit("series",
              "Series",
              series,
              { .tip = "The recorded series, by its name after the spacecraft's name in Results: pick one that a run of "
                       "this scenario records, or type a name. A run that does not record it has no value." });
    auto* note = new QLabel;
    note->setWordWrap(true);
    note->setProperty("tone", "caution");
    form.row(QString(), note);
    form.give("series note", note);
    const auto offeredNow = [&form, all = context.offers["series"_L1]] {
        QStringList names;
        for (const QJsonValue& name : all[form.record()["spacecraft"_L1].toString()].toArray())
            names << name.toString();
        return names;
    };
    form.on("spacecraft", [series, offeredNow](const QJsonValue&) { series->offer(offeredNow()); });
    const auto showNote = [&form, note, offeredNow, some = !context.offers["series"_L1].toObject().isEmpty()](
                              const QJsonValue&) {
        const QString text = form.record()["series"_L1].toString();
        const bool missing = some && !text.isEmpty() && !offeredNow().contains(text);
        if (missing)
            note->setText(QString("%1 does not record \"%2\" in this scenario, as far as the app can tell before a run: a "
                                  "run without it gives no value for this outcome.")
                              .arg(form.record()["spacecraft"_L1].toString(), text));
        form.setRowVisible("series note", missing);
    };
    form.on("spacecraft", showNote);
    form.on("series", showNote);
    form.choice("reduction",
                "Reduction",
                choicesOf(context.offers["reductions"_L1]),
                "How the run's samples become one number. \"Largest length of the vector\" takes all columns; the "
                "others take one column.");
    form.text("column",
              "Column",
              "One column of the series, for example x. Needed when the series has several columns; leave it empty for "
              "\"Largest length of the vector\".")
        ->setPlaceholderText("Not set");
}

/// Offers {"outcomes": [{"value", "text", "unit"}]} beside the names of the spacecraft. The record has the limit once,
/// beside its kind (form_fields.requirement_fields).
void
requirementPage(Form& form, const PageContext& context)
{
    const QJsonValue outcomes = context.offers["outcomes"_L1];
    form.text("name",
              "Name",
              "The requirement's label, unique in the list, e.g. its identifier in your requirements document.");
    form.name("spacecraft", "Spacecraft", namesOf(context.otherSpacecraft));
    form.choice("outcome",
                "Outcome",
                choicesOf(outcomes),
                "The run's figure the requirement limits: the same as Results › Overview shows for one run. A run that "
                "does not record it is not evaluated.");
    form.choice("limit_kind", "Limit", { { "at_least", "At least" }, { "at_most", "At most" } });
    NumberField* limit =
        form.loose("limit",
                   "Limit",
                   {},
                   { .minimum = -1e9, .maximum = 1e9, .decimals = 6, .special = "Not set", .specialIsNull = true },
                   "A run meets the requirement with its outcome at or above (At least) or at or below (At most) this "
                   "value, in the outcome's unit.");
    form.beside("limit_kind", limit);
    form.on("outcome", [outcomes, limit](const QJsonValue& outcome) {
        limit->setUnit(offered(outcomes, outcome)["unit"_L1].toString());
    });
    form.number("confidence",
                "Confidence [-]",
                { .minimum = 0,
                  .maximum = 0.999999,
                  .decimals = 6,
                  .step = 0.01,
                  .special = "Not set",
                  .specialIsNull = true },
                "The confidence of the upper bound on the probability of not meeting the requirement, between 0 and 1. "
                "You choose it: there is no default.");
    form.optionalNumber("max_probability",
                        "Judge against an allowed probability",
                        "Allowed probability [-]",
                        { .minimum = 0, .maximum = 0.999999, .decimals = 6, .step = 0.01 },
                        "The allowed probability of not meeting the requirement, from 0 up to 1.");
    form.field("max_probability?")
        ->setToolTip("With it, the batch says \"met\" when the upper bound is at or below the allowed probability of not "
                     "meeting the requirement, else \"not shown\".");
    form.on("max_probability",
            [&form](const QJsonValue& allowed) { form.setRowVisible("max_probability", allowed.isDouble()); });
}

/// Offers {"values": [{"value", "text", "owner", "targets", "ofTheRun"}], "most": how many values a variable can have}. The
/// record has a list as its text and a range beside it (form_fields.sweep_variable_fields).
void
sweepVariablePage(Form& form, const PageContext& context)
{
    const int most = context.offers["most"_L1].toInt();
    changedValue(form,
                 context.offers["values"_L1],
                 "The value each point of the sweep sets, from a fixed list: each has its unit, its limits and the checks "
                 "that this scenario can take it.",
                 "What the value belongs to: a spacecraft, a ground station, a labelled Mission Sequence command, or the "
                 "run itself.");
    form.choice("given", "Values given as", { { "list", "A list of values" }, { "range", "Evenly spaced values" } });
    form.text("values",
              "Values",
              QString("The values in the value's unit, separated by commas: 1 to %1.").arg(most))
        ->setPlaceholderText("400, 500, 600");
    form.number("start", "From", { .minimum = -kWide, .maximum = kWide, .decimals = 3 });
    form.number("stop", "To", { .minimum = -kWide, .maximum = kWide, .decimals = 3, .initial = 1 });
    form.number("count",
                "Count",
                { .minimum = 2, .maximum = double(most), .decimals = 0, .initial = 5, .whole = true });
    form.on("given", [&form](const QJsonValue& given) {
        const bool listed = given.toString() == "list"_L1;
        form.setRowVisible("values", listed);
        for (const char* path : { "start", "stop", "count" })
            form.setRowVisible(path, !listed);
    });
}

/// Offers {"values": [{"value", "text", "owner", "targets", "ofTheRun"}]}.
void
solveVariablePage(Form& form, const PageContext& context)
{
    changedValue(form,
                 context.offers["values"_L1],
                 "The value the solve may change: the values of the sweep's list that move a spacecraft (a burn, an orbit "
                 "element, a time of flight, ...).",
                 "What the value belongs to: a spacecraft, a labelled Mission Sequence command, or the run itself.");
    const Number any{ .minimum = -kWide, .maximum = kWide, .decimals = 6 };
    form.optionalNumber("perturbation",
                        "Perturbation",
                        {},
                        any,
                        "The change that measures how the goals move with this value, in its unit. Off: one part in "
                        "100,000 of the value (at least one unit's).");
    form.optionalNumber("minimum",
                        "Minimum",
                        {},
                        any,
                        "The least the value may take, in its unit. Off: the value's own range.");
    form.optionalNumber("maximum",
                        "Maximum",
                        {},
                        any,
                        "The most the value may take, in its unit. Off: the value's own range.");
    form.optionalNumber("max_step",
                        "Largest step",
                        {},
                        any,
                        "The most the value may change in one step, in its unit. Off: no limit. Set it when the start is "
                        "far off, so each step stays small.");
}

/// Offers {"commands": [their labels], "quantities": [{"value", "text"}]} beside the names of the spacecraft.
void
solveGoalPage(Form& form, const PageContext& context)
{
    QStringList commands;
    for (const QJsonValue& label : context.offers["commands"_L1].toArray())
        commands << label.toString();
    form.name("command",
              "After command",
              namesOf(commands),
              "The labelled Mission Sequence command: the goal is judged on the state right after it.");
    form.name("spacecraft", "Spacecraft", namesOf(context.otherSpacecraft), "Whose state the goal is judged on.");
    form.choice("quantity",
                "Quantity",
                choicesOf(context.offers["quantities"_L1]),
                "What of the state: a distance, a speed, a position component or an osculating element about the central "
                "body.");
    form.number("target",
                "Target",
                { .minimum = -kWide, .maximum = kWide, .decimals = 6 },
                "The value the quantity must have, in its unit.");
    form.number("tolerance",
                "Tolerance",
                { .minimum = 1e-12, .maximum = kWide, .decimals = 9, .initial = 0.1 },
                "The goal is met when the quantity is within this of its target, in its unit. An angle counts the short "
                "way round.");
}

} // namespace sms
