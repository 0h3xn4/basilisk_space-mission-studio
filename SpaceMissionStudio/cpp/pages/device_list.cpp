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

#include "device_list.h"

#include "choice_field.h"
#include "field_error.h"
#include "form.h"
#include "marks.h"
#include "measures.h"
#include "param_editor.h"

#include <QEvent>
#include <QFormLayout>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QScopedValueRollback>
#include <QVBoxLayout>

#include <algorithm>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kLeastRows = 3; // of the list, shown without a scroll bar
constexpr int kMostRows = 8;

QLabel*
label(const QString& text, const char* property, const QString& value)
{
    auto* label = new QLabel(text);
    label->setWordWrap(true);
    label->setProperty(property, value);
    return label;
}

/// What the catalogue says about a product.
QFrame*
card(const QJsonObject& product)
{
    auto* card = new QFrame;
    card->setObjectName(u"deviceCard"_s);
    card->setProperty("role", "card");
    auto* all = new QVBoxLayout(card);
    all->setContentsMargins(kSpaceMedium, kSpaceSmall, kSpaceMedium, kSpaceSmall);
    all->setSpacing(kSpaceSmall / 2);
    all->addWidget(label(product[u"title"].toString(), "role", u"section-title"_s));
    all->addWidget(label(product[u"country"].toString(), "tone", u"secondary"_s));
    all->addWidget(label(product[u"description"].toString(), "role", {}));
    auto* facts = new QGridLayout;
    facts->setHorizontalSpacing(kSpaceMedium);
    facts->setVerticalSpacing(kSpaceSmall / 2);
    facts->setColumnStretch(1, 1);
    const auto fact = [facts](const QString& name, const QString& text, const QString& tone) {
        if (text.isEmpty())
            return;
        const int row = facts->rowCount();
        facts->addWidget(label(name, "tone", u"secondary"_s), row, 0, Qt::AlignTop);
        auto* value = label(text, "tone", tone);
        value->setOpenExternalLinks(true);
        facts->addWidget(value, row, 1);
    };
    fact(u"Heritage"_s, product[u"heritage"].toString().toHtmlEscaped(), {});
    fact(u"Procurement"_s,
         product[u"procurement"].toString().toHtmlEscaped(),
         product[u"procurementTone"].toString());
    fact(u"Export control"_s, product[u"exportControl"].toString().toHtmlEscaped(), {});
    fact(u"Source"_s, u"<a href=\"%1\">%1</a>"_s.arg(product[u"source"].toString().toHtmlEscaped()), {});
    all->addLayout(facts);
    if (const QString notes = product[u"notes"].toString(); !notes.isEmpty())
        all->addWidget(label(u"<b>How the values were set:</b> "_s + notes.toHtmlEscaped(), "tone", u"secondary"_s));
    return card;
}

} // namespace

DeviceForm::DeviceForm(QJsonArray kinds, QWidget* parent)
    : QWidget(parent)
    , m_kinds(std::move(kinds))
    , m_kind(new ChoiceField)
    , m_name(new QLineEdit)
    , m_hint(label({}, "role", u"hint"_s))
    , m_catalog(new QWidget)
    , m_product(new ChoiceField)
    , m_apply(new QPushButton(u"Apply device values"_s))
    , m_reset(new QPushButton(u"Reset to template"_s))
    , m_legend(Form::quiet(
          label(u"Optional parameters use Basilisk's default unless ticked. Hover a name for details."_s, "role", {})))
    , m_params(new ParamEditor)
{
    const auto named = [](QWidget* widget, const QString& name, const QString& tip) {
        widget->setObjectName(name);
        widget->setToolTip(tip);
        widget->setProperty(kTold, true);
    };
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->setSpacing(kSpaceSmall);

    named(m_kind, u"kind_combo"_s, u"Which kind of hardware this is: it sets the parameters below."_s);
    m_kind->setProperty(kPath, u"kind"_s);
    for (const QJsonValue& kind : m_kinds) {
        m_kind->addItem(kind[u"label"].toString(), kind[u"kind"].toString());
        m_kind->setItemData(m_kind->count() - 1, kind[u"kind"].toString(), Qt::ToolTipRole);
    }
    named(m_name, u"name_edit"_s, {});
    m_name->setProperty(kPath, u"name"_s);
    auto* top = new QFormLayout;
    top->setHorizontalSpacing(kSpaceMedium);
    top->setVerticalSpacing(kSpaceSmall);
    top->addRow(u"Kind"_s, m_kind);
    top->addRow(u"Name"_s, m_name);
    all->addLayout(top);
    m_hint->setObjectName(u"hint_label"_s);
    all->addWidget(m_hint);

    m_catalog->setObjectName(u"catalog"_s);
    auto* catalog = new QVBoxLayout(m_catalog);
    catalog->setContentsMargins(0, 0, 0, 0);
    catalog->addWidget(label(u"Start from a real device"_s, "role", u"strong"_s));
    named(m_product,
          u"catalog_combo"_s,
          u"A real, commercially available device for this kind. Its card appears below; Apply fills the parameters "
          u"with its values."_s);
    m_product->setMaximumWidth(2 * kChoiceWidth); // a maker, a product and a country
    catalog->addWidget(m_product);
    named(m_apply,
          u"apply_catalog_button"_s,
          u"Fill the parameters with the selected device's values (overwrites the current ones)."_s);
    m_apply->setAutoDefault(false);
    catalog->addWidget(m_apply, 0, Qt::AlignLeft);
    all->addWidget(m_catalog);

    auto* title = new QHBoxLayout;
    title->addWidget(label(u"Parameters"_s, "role", u"strong"_s), 1);
    named(m_reset,
          u"reset_template_button"_s,
          u"Required parameters back to a working example; optional ones back to their defaults."_s);
    m_reset->setAutoDefault(false);
    title->addWidget(m_reset);
    all->addLayout(title);
    all->addWidget(m_legend);
    m_params->setProperty(kPath, u"params"_s);
    m_params->setProperty(kScope, true);
    all->addWidget(m_params);

    connect(m_kind, &QComboBox::currentIndexChanged, this, [this] {
        if (m_loading)
            return;
        m_edited[m_shown] = m_params->record();
        const QJsonObject now = kind();
        const auto before = m_edited.constFind(now[u"kind"].toString());
        showKind(before != m_edited.constEnd() ? *before : now[u"template"].toObject());
        emit edited();
    });
    connect(m_name, &QLineEdit::textChanged, this, [this] {
        checkName();
        if (!m_loading)
            emit edited();
    });
    connect(m_product, &QComboBox::currentIndexChanged, this, &DeviceForm::showCard);
    connect(m_apply, &QPushButton::clicked, this, [this] {
        QJsonObject params = kind()[u"template"].toObject();
        const QJsonObject product = kind()[u"catalog"][m_product->currentIndex() - 1].toObject();
        for (const auto& [key, value] : product[u"params"].toObject().asKeyValueRange())
            params.insert(key.toString(), value);
        showParams(params);
        emit edited();
    });
    connect(m_reset, &QPushButton::clicked, this, [this] {
        showParams(kind()[u"template"].toObject());
        emit edited();
    });
    connect(m_params, &ParamEditor::edited, this, &DeviceForm::edited);
}

QJsonObject
DeviceForm::kind() const
{
    const QString now = m_kind->currentData().toString();
    for (const QJsonValue& kind : m_kinds)
        if (kind[u"kind"].toString() == now)
            return kind.toObject();
    return { { u"kind"_s, now } };
}

void
DeviceForm::show(const QJsonObject& device, const QStringList& others)
{
    const QScopedValueRollback loading(m_loading, true);
    m_device = device;
    m_others = others;
    m_edited.clear();
    const QString kind = device[u"kind"].toString();
    if (m_kind->findData(kind) < 0)
        m_kind->addItem(kind, kind); // of a newer version: the scenario's check says what is wrong with it
    m_kind->setCurrentIndex(m_kind->findData(kind));
    m_name->setText(device[u"name"].toString());
    checkName();
    showKind(device[u"params"].toObject());
}

void
DeviceForm::showKind(const QJsonObject& params)
{
    const QJsonObject now = kind();
    m_hint->setText(now[u"hint"].toString());
    m_hint->setVisible(!m_hint->text().isEmpty());
    const QJsonArray products = now[u"catalog"].toArray();
    m_catalog->setVisible(!products.isEmpty());
    m_product->clear();
    m_product->addItem(u"None (custom values)"_s);
    for (const QJsonValue& product : products)
        m_product->addItem(product[u"name"].toString());
    showParams(params);
}

void
DeviceForm::showParams(const QJsonObject& params)
{
    const QJsonObject now = kind();
    m_shown = now[u"kind"].toString();
    const QJsonArray rows = now[u"params"].toArray();
    m_params->show(rows, u"This kind has no parameters."_s, params);
    m_reset->setHidden(rows.isEmpty()); // of a newer version: its template would only drop what the file has
    m_legend->setHidden(rows.isEmpty());
}

void
DeviceForm::showCard(int index)
{
    if (m_card != nullptr) {
        m_card->hide();
        m_card->deleteLater();
        m_card = nullptr;
    }
    m_apply->setEnabled(index > 0);
    if (index <= 0)
        return;
    m_card = card(kind()[u"catalog"][index - 1].toObject());
    m_catalog->layout()->addWidget(m_card);
}

void
DeviceForm::checkName()
{
    const QString name = m_name->text().trimmed();
    if (name.isEmpty())
        showFieldError(m_name, u"Name must not be empty"_s);
    else if (m_others.contains(name))
        showFieldError(m_name, u"'%1' already exists"_s.arg(name));
    else
        clearFieldError(m_name);
}

QJsonObject
DeviceForm::device(QString* problem) const
{
    problem->clear();
    const QString name = m_name->text().trimmed();
    if (name.isEmpty())
        *problem = u"name must not be empty"_s;
    else if (m_others.contains(name))
        *problem = u"a device named '%1' already exists"_s.arg(name);
    if (!problem->isEmpty())
        return {};
    QJsonObject device = m_device;
    device[u"kind"] = m_kind->currentData().toString();
    device[u"name"] = name;
    device[u"params"] = m_params->record();
    return device;
}

DeviceList::DeviceList(const QJsonArray& kinds, QWidget* parent)
    : ListEditor(parent)
    , m_kinds(kinds)
    , m_list(new QListWidget)
    , m_problem(new QFrame)
    , m_why(new QLabel)
    , m_form(new DeviceForm(kinds))
{
    setProperty(kScope, true);
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    m_list->setObjectName(u"list_widget"_s);
    m_list->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed); // no room over and under it on a tall page
    all->addWidget(m_list);
    auto* buttons = new QHBoxLayout;
    auto* add = new QPushButton(u"Add"_s);
    add->setObjectName(u"add_button"_s);
    add->setToolTip(u"Add a device of the first kind, with its template's values: its form opens below."_s);
    auto* remove = new QPushButton(u"Remove"_s);
    remove->setObjectName(u"remove_button"_s);
    for (QWidget* widget : std::initializer_list<QWidget*>{ m_list, add, remove }) {
        widget->setProperty(kPath, u""_s); // they edit the list itself
        widget->setProperty(kTold, true);
    }
    for (QPushButton* button : { add, remove }) {
        button->setAutoDefault(false);
        buttons->addWidget(button);
    }
    buttons->addStretch(1);
    all->addLayout(buttons);

    m_problem->setObjectName(u"problemBanner"_s);
    auto* line = new QHBoxLayout(m_problem);
    line->setContentsMargins(kSpaceMedium, kSpaceSmall, kSpaceSmall, kSpaceSmall);
    m_why->setObjectName(u"problem_label"_s);
    m_why->setWordWrap(true);
    line->addWidget(m_why, 1);
    m_problem->hide();
    all->addWidget(m_problem);
    m_form->setObjectName(u"device_form"_s);
    m_form->setProperty(kScope, true);
    m_form->hide();
    all->addWidget(m_form);

    connect(m_list, &QListWidget::currentRowChanged, this, &DeviceList::showRow);
    connect(m_list, &QListWidget::itemDoubleClicked, this, [this] { m_form->findChild<ChoiceField*>()->setFocus(); });
    connect(add, &QPushButton::clicked, this, &DeviceList::add);
    connect(remove, &QPushButton::clicked, this, &DeviceList::remove);
    connect(m_form, &DeviceForm::edited, this, &DeviceList::apply);
}

QStringList
DeviceList::names(qsizetype without) const
{
    QStringList names;
    for (qsizetype row = 0; row < m_devices.size(); ++row)
        if (row != without)
            names << m_devices[row][u"name"].toString();
    return names;
}

void
DeviceList::showNames()
{
    const QSignalBlocker quiet(m_list);
    while (m_list->count() > m_devices.size())
        delete m_list->takeItem(m_list->count() - 1);
    while (m_list->count() < m_devices.size())
        m_list->addItem(QString());
    for (int row = 0; row < m_devices.size(); ++row) {
        const QString kind = m_devices[row][u"kind"].toString();
        QString text = kind;
        for (const QJsonValue& known : m_kinds)
            if (known[u"kind"].toString() == kind)
                text = known[u"label"].toString();
        m_list->item(row)->setText(text + u": "_s + m_devices[row][u"name"].toString());
        m_list->item(row)->setToolTip(u"kind: "_s + kind);
    }
    fit();
}

// As high as its rows, so that the form of a device is near the list.
void
DeviceList::fit()
{
    const int row = m_list->count() > 0 ? m_list->sizeHintForRow(0) : fontMetrics().height() + kSpaceSmall;
    const int rows = std::clamp(m_list->count(), kLeastRows, kMostRows);
    m_list->setFixedHeight(rows * row + 2 * m_list->frameWidth() + kSpaceSmall);
}

void
DeviceList::changeEvent(QEvent* event)
{
    ListEditor::changeEvent(event);
    if (event->type() == QEvent::StyleChange || event->type() == QEvent::FontChange)
        fit();
}

void
DeviceList::setEntries(const QJsonArray& entries)
{
    const int row = m_list->currentRow();
    const bool same = row >= 0 && row < entries.size() && entries[row][u"name"] == m_devices[row][u"name"];
    const bool changed = same && entries[row] != m_devices[row];
    m_devices = entries;
    showNames();
    if (!same)
        m_list->setCurrentRow(-1);
    if (!same || changed)
        showRow(m_list->currentRow());
}

QJsonArray
DeviceList::entries(QString* problem) const
{
    problem->clear();
    return m_devices;
}

void
DeviceList::showRow(int row)
{
    m_problem->hide();
    m_form->setProperty(kPath, u"[%1]"_s.arg(row));
    m_form->setVisible(row >= 0);
    if (row >= 0)
        m_form->show(m_devices[row].toObject(), names(row));
}

void
DeviceList::apply()
{
    const int row = m_list->currentRow();
    QString problem;
    const QJsonObject device = m_form->device(&problem);
    m_why->setText(u"Not applied: "_s + problem);
    m_problem->setVisible(!problem.isEmpty());
    if (row < 0 || !problem.isEmpty() || device == m_devices[row].toObject())
        return;
    m_devices[row] = device;
    showNames();
    emit edited();
}

// A device of the first kind, with a name that is not taken ("star_tracker-2" after "star_tracker-1").
void
DeviceList::add()
{
    const QString kind = m_kinds[0][u"kind"].toString();
    const QStringList taken = names();
    int number = 1;
    while (taken.contains(u"%1-%2"_s.arg(kind).arg(number)))
        ++number;
    m_devices << QJsonObject{ { u"kind"_s, kind },
                              { u"name"_s, u"%1-%2"_s.arg(kind).arg(number) },
                              { u"params"_s, m_kinds[0][u"template"] },
                              { u"mount"_s, QJsonValue::Null } };
    showNames();
    m_list->setCurrentRow(m_list->count() - 1);
    emit edited();
    m_form->findChild<ChoiceField*>()->setFocus();
}

void
DeviceList::remove()
{
    const int row = m_list->currentRow();
    if (row < 0)
        return;
    m_devices.removeAt(row);
    showNames();
    {
        const QSignalBlocker quiet(m_list);
        m_list->setCurrentRow(-1);
        m_list->clearSelection();
    }
    showRow(-1);
    emit edited();
}

} // namespace sms
