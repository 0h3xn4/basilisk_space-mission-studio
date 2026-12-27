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

#include "record_list.h"

#include "flow_layout.h"
#include "form.h"
#include "marks.h"
#include "measures.h"

#include <QHeaderView>
#include <QPushButton>
#include <QSignalBlocker>
#include <QTableWidget>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kLeastHeight = 120; // [px]

} // namespace

RecordList::RecordList(Kind kind, QWidget* parent)
    : ListEditor(parent)
    , m_kind(std::move(kind))
    , m_table(new QTableWidget(0, static_cast<int>(m_kind.headings.size())))
    , m_fields(new Form)
{
    setProperty(kScope, true);
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    m_table->setObjectName(u"table"_s);
    m_table->setProperty(kTold, true);
    m_table->setProperty(kPath, u""_s); // it and the buttons edit the list itself
    m_table->setHorizontalHeaderLabels(m_kind.headings);
    m_table->horizontalHeader()->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    m_table->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    m_table->horizontalHeader()->setSectionResizeMode(m_table->columnCount() - 1, QHeaderView::Stretch);
    m_table->verticalHeader()->setVisible(false);
    m_table->verticalHeader()->setDefaultSectionSize(kRowHeight);
    m_table->setSelectionBehavior(QAbstractItemView::SelectRows);
    m_table->setSelectionMode(QAbstractItemView::SingleSelection);
    m_table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    m_table->setShowGrid(false);
    m_table->setMinimumHeight(kLeastHeight);
    all->addWidget(m_table);

    auto* holder = new QWidget;
    auto* buttons = new FlowLayout(holder);
    const auto button = [buttons](const QString& name, const QString& text, const QString& tip) {
        auto* one = new QPushButton(text);
        one->setObjectName(name);
        one->setToolTip(tip);
        one->setAutoDefault(false);
        one->setProperty(kTold, true);
        one->setProperty(kPath, u""_s);
        buttons->addWidget(one);
        return one;
    };
    const QString& item = m_kind.item;
    connect(button(u"add_button"_s, u"Add "_s + item, u"Add an %1 after the selected one."_s.arg(item)),
            &QPushButton::clicked,
            this,
            &RecordList::add);
    m_remove = button(u"remove_button"_s, u"Remove"_s, u"Remove the selected %1."_s.arg(item));
    connect(m_remove, &QPushButton::clicked, this, &RecordList::remove);
    if (m_kind.ordered) {
        m_up = button(u"up_button"_s, u"Move up"_s, u"Move the selected %1 up. %2"_s.arg(item, m_kind.orderTip).trimmed());
        m_down = button(u"down_button"_s, u"Move down"_s, u"Move the selected %1 down."_s.arg(item));
        connect(m_up, &QPushButton::clicked, this, [this] { move(-1); });
        connect(m_down, &QPushButton::clicked, this, [this] { move(1); });
    }
    all->addWidget(holder);

    m_fields->setObjectName(u"form_holder"_s);
    m_fields->setProperty(kScope, true);
    m_kind.fields(*m_fields);
    all->addWidget(m_fields);
    connect(m_table, &QTableWidget::itemSelectionChanged, this, &RecordList::showFields);
    connect(m_fields, &Form::edited, this, [this] {
        const int row = selected();
        if (row < 0)
            return;
        m_records[row] = m_kind.written ? m_kind.written(m_fields->record()) : m_fields->record();
        showRow(row);
        emit edited();
    });
    showFields();
}

QStringList
RecordList::texts(const QString& key) const
{
    QStringList texts;
    for (const QJsonValue& record : m_records)
        texts << record[key].toString();
    return texts;
}

int
RecordList::selected() const
{
    const QModelIndexList rows = m_table->selectionModel()->selectedRows();
    return rows.isEmpty() ? -1 : rows.first().row();
}

void
RecordList::setEntries(const QJsonArray& entries)
{
    m_records = entries;
    select(entries.isEmpty() ? -1 : 0);
}

QJsonArray
RecordList::entries(QString* problem) const
{
    problem->clear();
    return m_records;
}

void
RecordList::showRow(int row)
{
    const QStringList texts = m_kind.row(m_records[row].toObject());
    for (int column = 0; column < texts.size(); ++column) {
        if (m_table->item(row, column) == nullptr)
            m_table->setItem(row, column, new QTableWidgetItem);
        m_table->item(row, column)->setText(texts[column]);
    }
}

// Shows the records as they are now, and the fields of the one at `row`.
void
RecordList::select(int row)
{
    {
        const QSignalBlocker quiet(m_table);
        m_table->setRowCount(static_cast<int>(m_records.size()));
        for (int k = 0; k < m_records.size(); ++k)
            showRow(k);
        m_table->clearSelection();
        if (row >= 0)
            m_table->selectRow(row);
    }
    showFields();
}

void
RecordList::showFields()
{
    const int row = selected();
    const QString an = u"Off: select an "_s + m_kind.item;
    Form::setOffReason(m_remove,
                       row >= 0 && (!m_kind.keepsOne || m_records.size() > 1),
                       an + (m_kind.keepsOne ? u". There is always at least one."_s : u"."_s));
    if (m_kind.ordered) {
        Form::setOffReason(m_up, row > 0, an + u" below the first."_s);
        Form::setOffReason(m_down, row >= 0 && row < m_records.size() - 1, an + u" above the last."_s);
    }
    m_fields->setVisible(row >= 0);
    m_fields->setProperty(kPath, u"[%1]"_s.arg(row));
    if (row >= 0)
        m_fields->load(m_records[row].toObject());
}

void
RecordList::add()
{
    const int row = selected() >= 0 ? selected() + 1 : static_cast<int>(m_records.size());
    m_records.insert(row, m_kind.next(*this));
    select(row);
    emit edited();
}

void
RecordList::remove()
{
    const int row = selected();
    if (row < 0)
        return;
    m_records.removeAt(row);
    select(std::min(row, static_cast<int>(m_records.size()) - 1));
    emit edited();
}

void
RecordList::move(int by)
{
    const int row = selected();
    if (row < 0 || row + by < 0 || row + by >= m_records.size())
        return;
    const QJsonValue moved = m_records.takeAt(row);
    m_records.insert(row + by, moved);
    select(row + by);
    emit edited();
}

} // namespace sms
