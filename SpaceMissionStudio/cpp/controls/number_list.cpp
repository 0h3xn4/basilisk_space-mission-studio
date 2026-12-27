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

#include "number_list.h"

#include "marks.h"
#include "measures.h"
#include "number_field.h"

#include <QFormLayout>
#include <QLabel>
#include <QPushButton>
#include <QScopedValueRollback>

namespace sms {

NumberList::NumberList(Kind kind, QWidget* parent)
    : ListEditor(parent)
    , m_kind(std::move(kind))
    , m_rows(new QFormLayout)
    , m_nothing(new QLabel(m_kind.nothing))
{
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->setSpacing(kSpaceSmall / 2);
    m_rows->setContentsMargins(0, 0, 0, 0);
    m_rows->setFieldGrowthPolicy(QFormLayout::FieldsStayAtSizeHint);
    all->addLayout(m_rows);
    m_nothing->setObjectName(QStringLiteral("empty_label"));
    m_nothing->setWordWrap(true);
    m_nothing->setProperty("tone", "secondary");
    m_nothing->hide();
    all->addWidget(m_nothing);
    if (m_kind.item.isEmpty())
        return;
    auto* add = new QPushButton(QStringLiteral("Add ") + m_kind.item.toLower());
    add->setObjectName(QStringLiteral("add_button"));
    add->setAutoDefault(false);
    add->setProperty(kTold, true);
    all->addWidget(add, 0, Qt::AlignLeft);
    connect(add, &QPushButton::clicked, this, [this] {
        const QList<double> now = values();
        setValues(now + QList{ now.last() });
        emit edited();
    });
}

void
NumberList::setEntries(const QJsonArray& entries)
{
    QList<double> values;
    for (const QJsonValue& entry : entries)
        values << entry.toDouble();
    setValues(values);
}

QJsonArray
NumberList::entries(QString* problem) const
{
    problem->clear();
    QJsonArray entries;
    for (const double value : values())
        entries << value;
    return entries;
}

void
NumberList::setValues(const QList<double>& values)
{
    if (m_kind.item.isEmpty()) {
        build(m_names, values);
        return;
    }
    const QList<double> shown = values.isEmpty() ? QList{ m_kind.initial } : values;
    QStringList names;
    for (qsizetype k = 1; k <= shown.size(); ++k)
        names << QStringLiteral("%1 %2").arg(m_kind.item).arg(k);
    build(names, shown);
}

void
NumberList::setNames(const QStringList& names)
{
    build(names, values());
}

QList<NumberField*>
NumberList::fields() const
{
    return m_fields.first(m_names.size());
}

QList<double>
NumberList::values() const
{
    QList<double> values;
    for (const NumberField* field : fields())
        values << field->value();
    return values;
}

// A row that is not needed any more is hidden, for the next time: a click in it may have led here.
void
NumberList::build(const QStringList& names, QList<double> values)
{
    m_names = names;
    values.resize(names.size(), m_kind.initial);
    while (m_fields.size() < names.size())
        addRow();
    const QScopedValueRollback loading(m_loading, true);
    for (int k = 0; k < m_fields.size(); ++k) {
        const bool used = k < names.size();
        m_rows->setRowVisible(k, used);
        if (!used)
            continue;
        static_cast<QLabel*>(m_rows->itemAt(k, QFormLayout::LabelRole)->widget())->setText(names[k]);
        m_fields[k]->setValue(values[k]);
    }
    for (QPushButton* remove : m_removes)
        remove->setEnabled(names.size() > 1);
    m_nothing->setVisible(names.isEmpty() && !m_kind.nothing.isEmpty());
}

void
NumberList::addRow()
{
    auto* field = new NumberField(m_kind.minimum, m_kind.maximum, m_kind.initial, m_kind.decimals, m_kind.unit);
    field->setProperty(kTold, true);
    field->setFixedWidth(kNumberWidth);
    connect(field, &NumberField::valueChanged, this, [this] {
        if (!m_loading)
            emit edited();
    });
    m_fields << field;
    auto* name = new QLabel;
    name->setBuddy(field);
    if (m_kind.item.isEmpty()) {
        m_rows->addRow(name, field);
        return;
    }
    auto* remove = new QPushButton(QStringLiteral("Remove"));
    remove->setAutoDefault(false);
    remove->setProperty(kTold, true);
    connect(remove, &QPushButton::clicked, this, [this, k = m_removes.size()] {
        QList<double> left = values();
        left.removeAt(k);
        setValues(left);
        emit edited();
    });
    m_removes << remove;
    auto* holder = new QWidget;
    auto* side = new QHBoxLayout(holder);
    side->setContentsMargins(0, 0, 0, 0);
    side->addWidget(field);
    side->addWidget(remove);
    side->addStretch(1);
    m_rows->addRow(name, holder);
}

} // namespace sms
