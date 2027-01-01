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
#include "form.h"

#include "choice_field.h"
#include "form_grid.h"
#include "json_path.h"
#include "marks.h"
#include "measures.h"
#include "readouts.h"
#include "units.h"

#include <QFileDialog>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QLabel>
#include <QPushButton>
#include <QScopedValueRollback>
#include <QSignalBlocker>
#include <QStackedWidget>
#include <QVBoxLayout>

#include <numbers>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr const char* kOwnTip = "sms_own_tip"; // a field's tip without the reason why it is off

// The same steps as gui/display_units.py's, so a value reads and is written the same in both.
double
shown(double value, Scale scale)
{
    switch (scale) {
        case Scale::Kilo:
            return value / 1.0e3;
        case Scale::Mega:
            return value / 1.0e6;
        case Scale::Giga:
            return value / 1.0e9;
        case Scale::Degrees:
            return value * (180.0 / std::numbers::pi);
        case Scale::Percent:
            return value * 100.0;
        default:
            return value;
    }
}

double
recorded(double value, Scale scale)
{
    switch (scale) {
        case Scale::Kilo:
            return value * 1.0e3;
        case Scale::Mega:
            return value * 1.0e6;
        case Scale::Giga:
            return value * 1.0e9;
        case Scale::Degrees:
            return value / (180.0 / std::numbers::pi);
        case Scale::Percent:
            return value / 100.0;
        default:
            return value;
    }
}

/// Whether one of the two paths is of the other's value, a part of it, or a record that it is in; "" is all of it.
bool
related(const QString& one, const QString& other)
{
    const auto& [outer, inner] = std::minmax(one, other, [](const QString& a, const QString& b) { return a.size() < b.size(); });
    return outer.isEmpty() ||
           (inner.startsWith(outer) &&
            (inner.size() == outer.size() || inner[outer.size()] == u'.' || inner[outer.size()] == u'['));
}

QString
notFound(const QJsonValue& name)
{
    return u"%1 (not found in this scenario)"_s.arg(name.toString());
}

/// The layout that has `widget` in one of its rows, or nullptr.
QFormLayout*
formWith(const QWidget* widget)
{
    for (QFormLayout* one : widget->parentWidget() ? widget->parentWidget()->findChildren<QFormLayout*>()
                                                   : QList<QFormLayout*>())
        if (one->indexOf(widget) >= 0)
            return one;
    return nullptr;
}

} // namespace

Form::Form(QWidget* parent)
    : QWidget(parent)
    , m_page(new QVBoxLayout(this))
    , m_grid(new FormGrid(this))
{
    setObjectName("smsNativeForm"); // gui/widgets.py leaves what is in it as it is
    m_page->setContentsMargins(0, 0, 0, 0);
}

QGroupBox*
Form::group(const QString& title, const QString& tip, const QString& path)
{
    auto* group = new QGroupBox(title, this);
    group->setToolTip(tip);
    m_page->addWidget(group);
    m_group = group;
    m_rows = nullptr;
    m_columns = nullptr;
    if (!path.isEmpty())
        m_fields.insert(path, group);
    return group;
}

QGroupBox*
Form::optional(const QString& path, const QString& title, const QString& tip)
{
    QGroupBox* group = this->group(title, tip);
    group->setCheckable(true);
    group->setChecked(false);
    // The rows sit in a widget of their own, which is hidden while the group is off.
    auto* outer = new QVBoxLayout(group);
    outer->setContentsMargins(0, 0, 0, 0);
    auto* body = new QWidget(group);
    outer->addWidget(body);
    body->hide();
    group->setMaximumHeight(kGroupTitle); // Qt counts a title twice, in the margin and in the least height
    m_group = body;
    group->setProperty(kPath, path);
    m_fields.insert(path, group);
    m_bound.push_back({ path, [group](const QJsonValue& value) { group->setChecked(value.isObject()); }, {} });
    connect(group, &QGroupBox::toggled, this, [this, path, group, body](bool on) {
        body->setVisible(on);
        group->setMaximumHeight(on ? QWIDGETSIZE_MAX : kGroupTitle);
        if (m_loading)
            return;
        if (!on)
            m_left.insert(path, valueAt(m_record, path));
        change(path, on ? readAll(path) : QJsonValue(QJsonValue::Null));
    });
    return group;
}

void
Form::plain()
{
    m_group = nullptr;
    m_rows = nullptr;
    m_columns = nullptr;
}

void
Form::column(int stretch)
{
    m_stretch = stretch;
    if (!m_columns) {
        m_columns = new QHBoxLayout;
        lines()->addLayout(m_columns);
    }
    m_rows = nullptr;
    rows();
}

QStackedWidget*
Form::stack(const QString& path)
{
    m_stack = new QStackedWidget(this);
    m_page->addWidget(m_stack);
    give(path, m_stack);
    return m_stack;
}

void
Form::stackPage()
{
    m_group = new QWidget;
    m_stack->addWidget(m_group);
    m_rows = nullptr;
}

QFormLayout*
Form::rows()
{
    if (m_rows)
        return m_rows;
    m_rows = new QFormLayout;
    if (m_wide) {
        m_rows->setVerticalSpacing(kSpaceSmall);
        m_rows->setHorizontalSpacing(kSpaceMedium);
    }
    m_rows->setRowWrapPolicy(QFormLayout::WrapLongRows); // a row too wide for the page puts its field under its label
    if (m_columns)
        m_columns->addLayout(m_rows, m_stretch);
    else
        lines()->addLayout(m_rows);
    return m_rows;
}

// What the group that is filled now has below each other: rows of fields and widgets across the whole width.
QVBoxLayout*
Form::lines()
{
    if (!m_group)
        return m_page;
    if (!m_group->layout())
        new QVBoxLayout(m_group);
    return static_cast<QVBoxLayout*>(m_group->layout());
}

// A form layout gives a text that wraps, or a widget with one in it, less height than it needs: so not a row of it.
void
Form::across(QWidget* widget)
{
    lines()->addWidget(widget);
    m_rows = nullptr;
}

void
Form::add(const QString& label, const QString& path, QWidget* field, const QString& tip)
{
    field->setToolTip(tip);
    field->setProperty(kPath, path);
    if (label.isEmpty()) {
        rows()->addRow(field);
        return;
    }
    const auto [name, unit] = units::splitLabel(label);
    auto* text = new QLabel(unit ? name : label);
    if (unit)
        text->setProperty(kFullLabel, label); // messages name the field with its unit
    text->setBuddy(field);
    rows()->addRow(text, field);
}

void
Form::bind(const QString& path,
           QWidget* field,
           std::function<void(const QJsonValue&)> show,
           std::function<QJsonValue()> read)
{
    m_fields.insert(path, field);
    m_bound.push_back({ path, std::move(show), std::move(read) });
}

NumberField*
Form::newNumber(const QString& path, const QString& label, const Number& takes, const QString& tip, int width)
{
    auto* field = new NumberField(takes.minimum,
                                  takes.maximum,
                                  takes.initial,
                                  takes.decimals,
                                  units::splitLabel(label).second.value_or(QString()));
    field->setWhole(takes.whole);
    field->setSingleStep(takes.step);
    field->setSpecialValueText(takes.special);
    field->setMaximumWidth(width);
    field->setToolTip(tip);
    field->setProperty(kPath, path);
    field->setProperty(kTold, true);
    const bool null = takes.specialIsNull;
    const Scale scale = takes.scale;
    const double initial = takes.initial;
    const auto read = [field, scale, null] {
        const double value = field->value();
        return null && value == field->minimum() ? QJsonValue(QJsonValue::Null) : QJsonValue(recorded(value, scale));
    };
    const double none = null ? takes.minimum : initial;
    bind(
        path,
        field,
        [field, scale, initial, none](const QJsonValue& value) {
            field->setValue(value.isDouble() ? shown(value.toDouble(), scale) : value.isNull() ? none : initial);
        },
        read);
    return field;
}

NumberField*
Form::number(const QString& path, const QString& label, const Number& takes, const QString& tip)
{
    NumberField* field = newNumber(path, label, takes, tip, kNumberWidth);
    add(label, path, field, tip);
    connect(
        field, &NumberField::valueChanged, this, [this, path, read = m_bound.back().read] { change(path, read()); });
    return field;
}

NumberField*
Form::optionalNumber(const QString& path,
                     const QString& checkText,
                     const QString& label,
                     const Number& takes,
                     const QString& tip)
{
    const bool labelled = !units::splitLabel(label).first.isEmpty();
    QCheckBox* tick = newTick(path, checkText, labelled ? QString() : tip);
    NumberField* field = newNumber(path, label, takes, tip, kNumberWidth);
    if (labelled) {
        rows()->addRow(tick);
        add(label, path, field, tip);
    } else {
        rows()->addRow(tick, field);
    }
    bindTick(tick, field, path, true, takes.none);
    return field;
}

NumberField*
Form::numberWhile(QCheckBox* tick, const QString& path, const QString& label, const Number& takes, const QString& tip)
{
    NumberField* field = newNumber(path, label, takes, tip, kNumberWidth);
    add(label, path, field, tip);
    Bound& bound = m_bound.back();
    bound.read = [tick, none = takes.none, read = bound.read] { return tick->isChecked() ? read() : none; };
    const auto tell = [this, path, read = bound.read] { change(path, read()); };
    connect(tick, &QCheckBox::toggled, this, tell);
    connect(tick, &QCheckBox::toggled, field, &QWidget::setEnabled);
    connect(field, &NumberField::valueChanged, this, tell);
    field->setEnabled(tick->isChecked());
    return field;
}

NumberField*
Form::numberUnless(const QString& path,
                   const QString& label,
                   const QString& checkText,
                   const Number& takes,
                   const QString& tip)
{
    auto* holder = new QWidget;
    auto* side = new QHBoxLayout(holder);
    side->setContentsMargins(0, 0, 0, 0);
    QCheckBox* tick = newTick(path, checkText, tip);
    NumberField* field = newNumber(path, label, takes, tip, kNumberWidth);
    side->addWidget(field, 1);
    side->addWidget(tick);
    add(label, path, holder, tip);
    bindTick(tick, field, path, false, takes.none);
    return field;
}

// `field`, the last one bound, is in the record while `tick` is `ticked`; `none` stands there otherwise.
void
Form::bindTick(QCheckBox* tick, NumberField* field, const QString& path, bool ticked, const QJsonValue& none)
{
    Bound& bound = m_bound.back();
    bound.show = [tick, field, ticked, none, show = bound.show](const QJsonValue& value) {
        const bool there = value.isDouble() && value != none;
        tick->setChecked(there == ticked);
        field->setEnabled(there);
        if (there)
            show(value);
    };
    bound.read = [tick, ticked, none, read = bound.read] { return tick->isChecked() == ticked ? read() : none; };
    const auto tell = [this, path, read = bound.read] { change(path, read()); };
    connect(tick, &QCheckBox::toggled, field, [field, ticked](bool on) { field->setEnabled(on == ticked); });
    connect(tick, &QCheckBox::toggled, this, tell);
    connect(field, &NumberField::valueChanged, this, [tick, ticked, tell] {
        if (tick->isChecked() == ticked)
            tell();
    });
    field->setEnabled(tick->isChecked() == ticked);
}

// The numbers of one row, which the caller tells of.
QWidget*
Form::newNumbers(const QString& path,
                 const QString& label,
                 const Number& takes,
                 const QList<double>& initial,
                 const QString& tip,
                 QList<NumberField*>& fields)
{
    auto* holder = new QWidget;
    auto* side = new QHBoxLayout(holder);
    side->setContentsMargins(0, 0, 0, 0);
    side->setSpacing(kSpaceSmall);
    Number one = takes;
    for (const double value : initial) {
        one.initial = value;
        NumberField* field = newNumber(u"%1[%2]"_s.arg(path).arg(fields.size()), label, one, tip, kVectorWidth);
        field->setMinimumWidth(kVectorLeastWidth);
        side->addWidget(field);
        fields << field;
    }
    side->addStretch(1);
    m_fields.insert(path + u"[]"_s, holder);
    m_fields.insert(path, fields.front());
    return holder;
}

QList<NumberField*>
Form::numbers(const QString& path,
              const QString& label,
              const Number& takes,
              const QList<double>& initial,
              const QString& tip)
{
    QList<NumberField*> fields;
    QWidget* holder = newNumbers(path, label, takes, initial, tip, fields);
    add(label, path, holder, tip);
    for (NumberField* field : fields)
        connect(field, &NumberField::valueChanged, this, [this, field, scale = takes.scale](double value) {
            change(field->property(kPath).toString(), recorded(value, scale));
        });
    return fields;
}

QCheckBox*
Form::newTick(const QString& path, const QString& text, const QString& tip)
{
    auto* tick = new QCheckBox(text);
    tick->setToolTip(tip);
    tick->setProperty(kPath, path);
    tick->setProperty(kTold, true);
    m_fields.insert(path + u'?', tick);
    return tick;
}

QList<NumberField*>
Form::optionalNumbers(const QString& path,
                      const QString& checkText,
                      const QString& checkTip,
                      bool ticked,
                      const QString& label,
                      const Number& takes,
                      const QList<double>& initial,
                      const QString& tip)
{
    QCheckBox* tick = newTick(path, checkText, checkTip);
    const std::size_t first = m_bound.size();
    QList<NumberField*> fields;
    QWidget* holder = newNumbers(path, label, takes, initial, tip, fields);
    if (label.isEmpty()) {
        holder->setProperty(kPath, path);
        rows()->addRow(tick, holder);
    } else {
        rows()->addRow(tick);
        add(label, path, holder, tip);
    }
    // One value of the record: the whole list or null.
    std::vector<std::function<void(const QJsonValue&)>> show;
    for (std::size_t k = first; k < m_bound.size(); ++k)
        show.push_back(m_bound[k].show);
    m_bound.resize(first);
    tick->setChecked(!ticked);
    holder->setEnabled(false);
    const auto read = [tick, ticked, fields, scale = takes.scale] {
        if (tick->isChecked() != ticked)
            return QJsonValue(QJsonValue::Null);
        QJsonArray values;
        for (const NumberField* field : fields)
            values << recorded(field->value(), scale);
        return QJsonValue(values);
    };
    m_bound.push_back({ path,
                        [tick, ticked, show](const QJsonValue& value) {
                            tick->setChecked(value.isArray() == ticked);
                            for (std::size_t k = 0; k < show.size(); ++k)
                                show[k](value.toArray().at(static_cast<qsizetype>(k)));
                        },
                        read });
    connect(tick, &QCheckBox::toggled, holder, [holder, ticked](bool on) { holder->setEnabled(on == ticked); });
    connect(tick, &QCheckBox::toggled, this, [this, path, read] { change(path, read()); });
    for (NumberField* field : fields)
        connect(field, &NumberField::valueChanged, this, [this, path, holder, read] {
            if (holder->isEnabledTo(holder->parentWidget()))
                change(path, read());
        });
    return fields;
}

QCheckBox*
Form::check(const QString& path, const QString& text, const QString& tip, bool initial)
{
    auto* field = new QCheckBox(text);
    field->setToolTip(tip);
    field->setProperty(kPath, path);
    field->setProperty(kTold, true);
    rows()->addRow(field);
    bind(
        path,
        field,
        [field, initial](const QJsonValue& value) { field->setChecked(value.toBool(initial)); },
        [field] { return QJsonValue(field->isChecked()); });
    connect(field, &QCheckBox::toggled, this, [this, path](bool on) { change(path, on); });
    return field;
}

ChoiceField*
Form::choice(const QString& path, const QString& label, const QList<Choice>& choices, const QString& tip)
{
    auto* field = new ChoiceField;
    field->setProperty(kTold, true);
    for (const Choice& one : choices) {
        field->addItem(one.text, one.value.toVariant());
        if (!one.tip.isEmpty())
            field->setItemData(field->count() - 1, one.tip, Qt::ToolTipRole);
    }
    add(label, path, field, tip);
    bind(
        path,
        field,
        [field](const QJsonValue& value) {
            if (value.isString() && field->findData(value.toVariant()) < 0)
                field->addItem(value.toString(), value.toVariant()); // the scenario's check says what is wrong with it
            field->setCurrentIndex(value.isUndefined() ? 0 : field->findData(value.toVariant()));
        },
        [field] { return QJsonValue::fromVariant(field->currentData()); });
    connect(field, &QComboBox::currentIndexChanged, this, [this, path, field](int index) {
        if (index >= 0)
            change(path, QJsonValue::fromVariant(field->itemData(index)));
    });
    return field;
}

NumberField*
Form::numberOf(const QString& path,
               const QList<Alternative>& fields,
               const QString& tip,
               const QString& unit,
               const Number& takes,
               const QString& numberTip)
{
    auto* which = new ChoiceField;
    which->setToolTip(tip);
    which->setProperty(kPath, path);
    which->setProperty(kTold, true);
    for (const Alternative& one : fields)
        which->addItem(one.text, one.value);
    bind(
        path,
        which,
        [which](const QJsonValue& value) { which->setCurrentIndex(std::max(0, which->findData(value.toVariant()))); },
        [which] { return QJsonValue::fromVariant(which->currentData()); });
    NumberField* number = newNumber(fields.front().path, {}, takes, numberTip, kNumberWidth);
    number->setUnit(unit);
    rows()->addRow(which, number);
    m_bound.pop_back();
    for (int k = 0; k < fields.size(); ++k) {
        bind(
            fields[k].path,
            number,
            [which, number, k, initial = takes.initial](const QJsonValue& value) {
                if (which->currentIndex() == k)
                    number->setValue(value.toDouble(initial));
            },
            [which, number, k] {
                return which->currentIndex() == k ? QJsonValue(number->value()) : QJsonValue(QJsonValue::Null);
            });
    }
    connect(number, &NumberField::valueChanged, this, [this, which, fields](double value) {
        change(fields[which->currentIndex()].path, value);
    });
    connect(which, &QComboBox::currentIndexChanged, this, [this, which, number, fields, path](int index) {
        number->setProperty(kPath, fields[index].path);
        if (m_loading)
            return;
        change(path, fields[index].value);
        for (int k = 0; k < fields.size(); ++k)
            change(fields[k].path, k == index ? QJsonValue(number->value()) : QJsonValue(QJsonValue::Null));
    });
    return number;
}

void
Form::edit(const QString& path, const QString& label, ValueEditor* editor, const Editor& takes)
{
    editor->setProperty(kTold, true);
    add(label, path, editor, takes.tip);
    const auto read = [this, editor, path] {
        QString problem;
        const QJsonValue value = editor->value(&problem);
        return problem.isEmpty() ? value : valueAt(m_record, path);
    };
    bind(
        path,
        editor,
        [editor, takes](const QJsonValue& value) {
            const bool none = value.isUndefined() || value.isNull() || (takes.neverEmpty && value.toArray().isEmpty());
            editor->setValue(none ? takes.initial : value);
        },
        read);
    connect(editor, &ValueEditor::edited, this, [this, path, read] { change(path, read()); });
}

void
Form::offer(const QString& path, const QList<Choice>& choices)
{
    auto* field = qobject_cast<ChoiceField*>(m_fields.value(path));
    const QJsonValue now = valueAt(m_record, path);
    const QSignalBlocker quiet(field);
    field->clear();
    for (const Choice& one : choices) {
        field->addItem(one.text, one.value.toVariant());
        field->setItemData(field->count() - 1, one.tip.isEmpty() ? QVariant() : one.tip, Qt::ToolTipRole);
    }
    const auto known = std::ranges::find(choices, now, &Choice::value);
    if (known == choices.end() && m_fresh && !now.toString().isEmpty())
        field->addItem(notFound(now), now.toVariant());
    const int at = known != choices.end() ? static_cast<int>(known - choices.begin()) : m_fresh ? field->findData(now.toVariant()) : 0;
    field->setCurrentIndex(std::max(0, at));
    const QJsonValue picked = QJsonValue::fromVariant(field->currentData());
    if (picked != now)
        fill(path, picked);
}

ChoiceField*
Form::name(const QString& path, const QString& label, const QStringList& names, const QString& none, const QString& tip)
{
    QList<Choice> items;
    for (const QString& one : names)
        items << Choice{ one, one };
    if (names.isEmpty())
        items << Choice{ QJsonValue::Null, none };
    ChoiceField* field = name(path, label, items, tip);
    field->setEnabled(!names.isEmpty());
    return field;
}

ChoiceField*
Form::name(const QString& path, const QString& label, const QList<Choice>& items, const QString& tip)
{
    ChoiceField* field = choice(path, label, items, tip);
    Bound& bound = m_bound.back();
    bound.show = [field, show = bound.show](const QJsonValue& value) {
        if (!value.toString().isEmpty() && field->findData(value.toVariant()) < 0)
            field->addItem(notFound(value), value.toVariant());
        show(value);
    };
    return field;
}

QLineEdit*
Form::text(const QString& path, const QString& label, const QString& tip)
{
    auto* field = new QLineEdit;
    field->setProperty(kTold, true);
    add(label, path, field, tip);
    bind(
        path,
        field,
        [field](const QJsonValue& value) {
            if (value.toString() == field->text())
                return;
            field->setText(value.toString());
            field->setCursorPosition(0); // a long text shows its start
        },
        [field] { return QJsonValue(field->text()); });
    connect(field, &QLineEdit::textChanged, this, [this, path](const QString& text) { change(path, text); });
    return field;
}

QLineEdit*
Form::file(const QString& path, const QString& label, const File& takes, const QString& tip)
{
    auto* holder = new QWidget;
    auto* side = new QHBoxLayout(holder);
    side->setContentsMargins(0, 0, 0, 0);
    auto* field = new QLineEdit;
    field->setPlaceholderText(takes.placeholder);
    field->setProperty(kTold, true);
    auto* browse = new QPushButton(u"Browse..."_s);
    side->addWidget(field, 1);
    side->addWidget(browse);
    add(label, path, holder, tip);
    field->setProperty(kPath, path);
    field->setToolTip(tip);
    bind(
        path,
        field,
        [field](const QJsonValue& value) { field->setText(value.toString()); },
        [field] {
            const QString text = field->text().trimmed();
            return text.isEmpty() ? QJsonValue(QJsonValue::Null) : QJsonValue(text);
        });
    give(path + u" browse"_s, browse);
    connect(field, &QLineEdit::textChanged, this, [this, path, read = m_bound.back().read] { change(path, read()); });
    connect(browse, &QPushButton::clicked, this, [this, field, takes] {
        const QString chosen = QFileDialog::getOpenFileName(this, takes.title, {}, takes.filter);
        if (!chosen.isEmpty())
            field->setText(chosen);
    });
    return field;
}

NumberField*
Form::loose(const QString& path, const QString& name, const QString& unit, const Number& takes, const QString& tip)
{
    NumberField* field = newNumber(path, {}, takes, tip, kNumberWidth);
    field->setUnit(unit);
    field->setAccessibleName(name);
    connect(
        field, &NumberField::valueChanged, this, [this, path, read = m_bound.back().read] { change(path, read()); });
    return field;
}

QLabel*
Form::count(const QString& path, const QString& label, const QString& none)
{
    auto* field = new QLabel;
    m_fields.insert(path, field);
    add(label, path, field, {});
    on(path, [field, none](const QJsonValue& value) {
        field->setText(value.isDouble()  ? QString::number(value.toDouble())
                       : value.isArray() ? QString::number(value.toArray().size())
                                         : none);
    });
    return field;
}

QLabel*
Form::fact(const QString& label, const QString& text, const QString& tip, const QString& path)
{
    auto* field = new QLabel(text);
    field->setToolTip(tip);
    rows()->addRow(label, field);
    if (!path.isEmpty())
        give(path, field);
    return field;
}

QPushButton*
Form::button(const QString& path, const QString& text, const QString& tip, QWidget* beside)
{
    auto* button = new QPushButton(text);
    button->setToolTip(tip);
    give(path, button);
    if (!beside) {
        button->setSizePolicy(QSizePolicy::Maximum, button->sizePolicy().verticalPolicy()); // not across the page
        rows()->addRow(button);
        return button;
    }
    auto* side = new QHBoxLayout;
    side->addWidget(button);
    side->addWidget(beside);
    side->addStretch(1);
    rows()->addRow(side);
    return button;
}

void
Form::give(const QString& path, QWidget* widget)
{
    m_fields.insert(path, widget);
}

QLabel*
Form::quiet(QLabel* label)
{
    label->setProperty("tone", "secondary");
    return label;
}

QLabel*
Form::told(const QString& name, const QString& tone)
{
    auto* label = new QLabel;
    label->setWordWrap(true);
    label->setProperty("tone", tone);
    rows()->addRow(QString(), label);
    give(name, label);
    setRowVisible(name, false);
    hear(name, [this, label, name](const QJsonValue& text) {
        label->setText(text.toString());
        setRowVisible(name, !label->text().isEmpty());
    });
    return label;
}

void
Form::setOwnTip(QWidget* field, const QString& tip)
{
    field->setProperty(kOwnTip, tip);
}

void
Form::setOffReason(QWidget* field, bool on, const QString& reason)
{
    if (!field->property(kOwnTip).isValid())
        field->setProperty(kOwnTip, field->toolTip());
    const QString own = field->property(kOwnTip).toString();
    field->setEnabled(on);
    field->setToolTip(on ? own : own.isEmpty() ? reason : reason + u"\n\n"_s + own);
}

QLabel*
Form::note(const QString& text, const QString& path)
{
    auto* label = new QLabel(text);
    if (!path.isEmpty())
        m_fields.insert(path, label);
    label->setWordWrap(true);
    across(label);
    return label;
}

void
Form::row(QWidget* widget)
{
    rows()->addRow(widget);
}

void
Form::row(const QString& label, QWidget* widget)
{
    rows()->addRow(label, widget);
}

void
Form::beside(const QString& path, QWidget* widget)
{
    QWidget* field = m_fields.value(path);
    QFormLayout* form = formWith(field);
    int line = 0;
    QFormLayout::ItemRole role{};
    form->getWidgetPosition(field, &line, &role);
    auto* holder = new QWidget;
    auto* side = new QHBoxLayout(holder);
    side->setContentsMargins(0, 0, 0, 0);
    form->removeWidget(field);
    // A tick box keeps its own width: all of it answers a click. A button shares the row with its field.
    const bool ticks = qobject_cast<QCheckBox*>(widget) != nullptr;
    side->addWidget(field, ticks || qobject_cast<QPushButton*>(widget) ? 1 : 0);
    side->addWidget(widget, ticks ? 0 : 1);
    form->setWidget(line, role, holder);
}

void
Form::setLabel(const QString& path, const QString& text)
{
    QWidget* field = m_fields.value(path);
    qobject_cast<QLabel*>(formWith(field)->labelForField(field))->setText(text);
}

QWidget*
Form::slot(const QString& path, const QString& label)
{
    auto* place = new QWidget;
    if (label.isEmpty()) {
        if (!path.contains(u' ')) // else a name for field() only
            place->setProperty(kPath, path);
        rows()->addRow(place);
    } else {
        add(label, path, place, {});
    }
    m_fields.insert(path, place);
    return place;
}

void
Form::put(const QString& path, QWidget* widget)
{
    QWidget* place = m_fields.value(path);
    if (!place)
        return;
    QFormLayout* form = formWith(place);
    if (!form)
        return;
    if (auto* label = qobject_cast<QLabel*>(form->labelForField(place)))
        label->setBuddy(widget);
    const bool shown = !widget->isHidden() || !widget->testAttribute(Qt::WA_WState_ExplicitShowHide);
    widget->setParent(place->parentWidget());
    delete form->replaceWidget(place, widget);
    widget->setVisible(shown);
    if (!path.contains(u' '))
        widget->setProperty(kPath, path);
    m_fields.insert(path, widget);
    delete place;
}

void
Form::finish()
{
    m_page->addStretch(1);
}

void
Form::load(const QJsonObject& record)
{
    m_record = record;
    m_left.clear();
    showAll({});
    const QScopedValueRollback fresh(m_fresh, true);
    follow({});
}

void
Form::set(const QString& path, const QJsonValue& value)
{
    setValueAt(m_record, path, value);
    showAll(path);
    follow(path);
}

void
Form::fill(const QString& path, const QJsonValue& value)
{
    const qsizetype dot = path.lastIndexOf(u'.');
    if (dot < 0 || valueAt(m_record, path.first(dot)).isObject()) {
        set(path, value);
        return;
    }
    const QScopedValueRollback loading(m_loading, true);
    for (const Bound& bound : m_bound)
        if (bound.path == path)
            bound.show(value);
}

// Shows the record in every field that shows the value at `under`, a part of it, or a value that it is a part of.
void
Form::showAll(const QString& under)
{
    const QScopedValueRollback loading(m_loading, true);
    for (const Bound& bound : m_bound)
        if (related(bound.path, under))
            bound.show(valueAt(m_record, bound.path));
}

// The record at `path` as its fields hold it, with what a ticked-off one had and no field shows.
QJsonValue
Form::readAll(const QString& path) const
{
    QJsonObject record{ { u"record"_s, m_left.value(path) } };
    for (const Bound& bound : m_bound)
        if (bound.read && bound.path.startsWith(path + u'.'))
            setValueAt(record, u"record"_s + bound.path.mid(path.size()), bound.read());
    return record.value(u"record"_s);
}

void
Form::on(const QString& path, std::function<void(const QJsonValue&)> follow)
{
    follow(valueAt(m_record, path));
    m_followers.emplace_back(path, std::move(follow));
}

// Tells what follows the value at `path`, a part of it, or a record that it is in.
void
Form::hear(const QString& name, std::function<void(const QJsonValue&)> take)
{
    m_hearers.emplace_back(name, std::move(take));
}

void
Form::readout(const QString& name, Readout* shown)
{
    m_fields.insert(name, shown);
    across(shown);
    hear(name, [shown](const QJsonValue& value) { shown->present(value); });
}

void
Form::tell(const QJsonObject& values)
{
    const int told = ++m_told;
    for (const auto& [name, take] : m_hearers) {
        if (values.contains(name))
            take(values[name]);
        if (told != m_told) // what it did changed the record, and the app has told anew
            return;
    }
}

void
Form::follow(const QString& path)
{
    for (const auto& [of, call] : m_followers)
        if (related(of, path))
            call(valueAt(m_record, of));
}

void
Form::change(const QString& path, const QJsonValue& value)
{
    if (m_loading)
        return;
    setValueAt(m_record, path, value);
    follow(path);
    emit edited(path, value);
}

void
Form::setRowVisible(const QString& path, bool visible)
{
    QWidget* field = m_fields.value(path);
    for (QWidget* widget = field; widget && widget != this; widget = widget->parentWidget())
        if (QFormLayout* form = formWith(widget)) {
            form->setRowVisible(widget, visible);
            return;
        }
    if (field)
        field->setVisible(visible);
}

void
Form::showEvent(QShowEvent* event)
{
    m_grid->align(); // before the first picture, not after it
    QWidget::showEvent(event);
}

} // namespace sms
