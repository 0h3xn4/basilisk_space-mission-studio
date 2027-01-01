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
// A drop-down list of a form.

#include "table_editor.h"

#include "choice_field.h"
#include "json_path.h"
#include "marks.h"
#include "measures.h"
#include "units.h"

#include <QHBoxLayout>
#include <QHeaderView>
#include <QPushButton>
#include <QStyledItemDelegate>
#include <QTableWidget>

#include <algorithm>
#include <cmath>
#include <set>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kLeastHeight = 120;  // [px]
constexpr int kKept = Qt::UserRole; // the text that the cell was shown with, and the record's value for it

using Column = TableEditor::Column;
using Takes = TableEditor::Takes;

QString
joined(const QJsonArray& numbers, const QString& between, int digits)
{
    QStringList parts;
    for (const QJsonValue& number : numbers)
        parts << QString::number(number.toDouble(), 'g', digits);
    return parts.join(between);
}

/// The numbers of a text; empty when one does not read.
QJsonArray
numbersOf(const QString& text, QChar between)
{
    QJsonArray numbers;
    for (const QString& part : text.split(between)) {
        bool ok = false;
        const double value = part.trimmed().toDouble(&ok);
        if (!ok || !std::isfinite(value))
            return {};
        numbers << value;
    }
    return numbers;
}

QString
shown(const QJsonValue& value, const Column& column, int digits)
{
    switch (column.takes) {
        case Takes::Text:
            return value.toString();
        case Takes::YesNo:
            return value.toBool() ? u"yes"_s : u"no"_s;
        case Takes::Word: {
            for (const auto& [name, words] : column.words)
                if (name == value.toString())
                    return words;
            return value.toString();
        }
        case Takes::Matrix: {
            const QJsonArray all = value.toArray();
            const auto isZero = [&all](int at) { return all[at].toDouble() == 0.0; };
            const bool diagonal = all.size() == 9 && isZero(1) && isZero(2) && isZero(3) && isZero(5) && isZero(6) &&
                                  isZero(7);
            return joined(diagonal ? QJsonArray{ all[0], all[4], all[8] } : all, u", "_s, digits);
        }
        case Takes::Moves: {
            QStringList moves;
            for (const QJsonValue& move : value.toArray())
                moves << joined(move.toArray(), u": "_s, digits);
            return moves.join(u"; "_s);
        }
        case Takes::Vector:
            return joined(value.toArray(), u", "_s, digits);
        case Takes::Number:
        case Takes::NumberOrNone:
            break;
    }
    return value.isDouble() ? QString::number(value.toDouble() * column.scale, 'g', digits) : QString();
}

/// As Python writes a text in a message.
QString
quoted(const QString& text)
{
    const QChar mark = text.contains(u'\'') && !text.contains(u'"') ? u'"' : u'\'';
    QString inside = text;
    inside.replace(u'\\', u"\\\\"_s);
    if (mark == u'\'')
        inside.replace(u'\'', u"\\'"_s);
    return mark + inside + mark;
}

/// A cell whose values are known is edited with a list of them.
class WordDelegate : public QStyledItemDelegate
{
  public:
    WordDelegate(const Column& column, QObject* parent)
        : QStyledItemDelegate(parent)
        , m_words(column.words)
    {
    }

    QWidget*
    createEditor(QWidget* parent, const QStyleOptionViewItem&, const QModelIndex&) const override
    {
        auto* list = new ChoiceField(parent);
        for (const auto& [name, words] : m_words)
            list->addItem(words, name);
        return list;
    }
    void
    setEditorData(QWidget* editor, const QModelIndex& index) const override
    {
        auto* list = static_cast<QComboBox*>(editor);
        list->setCurrentIndex(std::max(0, list->findText(index.data(Qt::EditRole).toString(), Qt::MatchFixedString)));
    }
    void
    setModelData(QWidget* editor, QAbstractItemModel* model, const QModelIndex& index) const override
    {
        model->setData(index, static_cast<QComboBox*>(editor)->currentText());
    }

  private:
    QList<std::pair<QString, QString>> m_words;
};

} // namespace

TableEditor::TableEditor(Kind kind, QWidget* parent)
    : ListEditor(parent)
    , m_kind(std::move(kind))
    , m_table(new QTableWidget(0, static_cast<int>(m_kind.columns.size())))
{
    auto* rows = new QVBoxLayout(this);
    rows->setContentsMargins(0, 0, 0, 0);
    QStringList headings;
    for (const Column& column : m_kind.columns)
        headings << column.heading;
    m_table->setHorizontalHeaderLabels(headings);
    m_table->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
    m_table->horizontalHeader()->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    m_table->verticalHeader()->setVisible(false);
    m_table->verticalHeader()->setDefaultSectionSize(kRowHeight);
    m_table->setShowGrid(false);
    m_table->setMinimumHeight(kLeastHeight);
    m_table->setToolTip(m_kind.tip);
    for (int k = 0; m_kind.rightAligned && k < m_kind.columns.size(); ++k)
        if (m_kind.columns[k].takes == Takes::Number)
            m_table->horizontalHeaderItem(k)->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
    m_table->setProperty(kTold, true);
    m_table->setObjectName(u"table"_s);
    for (int column = 0; column < m_kind.columns.size(); ++column)
        if (m_kind.columns[column].takes == Takes::Word)
            m_table->setItemDelegateForColumn(column, new WordDelegate(m_kind.columns[column], m_table));
    rows->addWidget(m_table);

    m_buttons = new QHBoxLayout;
    m_buttons->addStretch(1);
    rows->addLayout(m_buttons);
    connect(addButton(u"add_button"_s, u"Add"_s), &QPushButton::clicked, this, [this] {
        append(m_kind.next(*this));
    });
    connect(addButton(u"remove_button"_s, u"Remove"_s),
            &QPushButton::clicked,
            this,
            &TableEditor::remove);
    const auto told = [this] {
        if (!m_loading)
            emit edited();
    };
    connect(m_table, &QTableWidget::itemChanged, this, told);
    connect(m_table->model(), &QAbstractItemModel::rowsRemoved, this, told);
}

QPushButton*
TableEditor::addButton(const QString& name, const QString& text, const QString& tip)
{
    auto* button = new QPushButton(text);
    button->setObjectName(name);
    button->setToolTip(tip);
    button->setAutoDefault(false);
    button->setProperty(kTold, true);
    m_buttons->insertWidget(m_buttons->count() - 1, button);
    return button;
}

void
TableEditor::setEntries(const QJsonArray& entries)
{
    m_loading = true;
    m_table->setRowCount(0);
    m_loading = false;
    for (const QJsonValue& entry : entries)
        show(entry);
}

void
TableEditor::append(const QJsonValue& entry)
{
    show(entry);
    emit edited();
}

void
TableEditor::show(const QJsonValue& entry)
{
    m_loading = true;
    const int row = m_table->rowCount();
    m_table->insertRow(row);
    for (int k = 0; k < m_kind.columns.size(); ++k) {
        const Column& column = m_kind.columns[k];
        const QJsonValue value = valueAt(entry, column.key);
        const QString text = shown(value, column, m_kind.digits);
        auto* item = new QTableWidgetItem(text);
        item->setData(kKept, QVariantList{ text, value.toVariant() });
        if (m_kind.rightAligned && value.isDouble())
            item->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
        m_table->setItem(row, k, item);
    }
    m_loading = false;
}

void
TableEditor::remove()
{
    std::set<int, std::greater<>> rows;
    for (const QModelIndex& index : m_table->selectionModel()->selectedIndexes())
        rows.insert(index.row());
    if (rows.empty() && m_table->rowCount() > 0)
        rows.insert(m_table->rowCount() - 1);
    if (rows.empty())
        return;
    m_loading = true;
    for (const int row : rows)
        m_table->removeRow(row);
    m_loading = false;
    emit edited();
}

int
TableEditor::rowCount() const
{
    return m_table->rowCount();
}

QString
TableEditor::cell(int row, int column) const
{
    const QTableWidgetItem* item = m_table->item(row, column);
    return item != nullptr ? item->text().trimmed() : QString();
}

QJsonValue
TableEditor::cellValue(int row, int at, QString* problem) const
{
    const Column& column = m_kind.columns[at];
    const QString text = cell(row, at);
    if (const QTableWidgetItem* item = m_table->item(row, at)) {
        const QVariantList kept = item->data(kKept).toList();
        if (kept.size() == 2 && kept[0].toString() == text)
            return QJsonValue::fromVariant(kept[1]); // not edited: every digit
    }
    const auto refuse = [&](const QString& why) {
        *problem = u"%1 row %2: %3 %4 %5"_s
                       .arg(m_kind.what, QString::number(row + 1), column.heading, quoted(text), why);
        return QJsonValue();
    };
    switch (column.takes) {
        case Takes::Text:
            return text;
        case Takes::NumberOrNone:
            if (text.isEmpty())
                return {};
            [[fallthrough]];
        case Takes::Number: {
            if (const QString why = units::ambiguousComma(text); !why.isEmpty()) {
                *problem = u"%1 row %2: %3 %4"_s.arg(m_kind.what, QString::number(row + 1), column.heading, why);
                return {};
            }
            const auto value = units::cellNumber(text);
            return value ? QJsonValue(*value / column.scale) : refuse(u"is not a number"_s);
        }
        case Takes::YesNo:
            if (text.compare(u"yes", Qt::CaseInsensitive) != 0 && text.compare(u"no", Qt::CaseInsensitive) != 0)
                return refuse(u"must be yes or no"_s);
            return text.compare(u"yes", Qt::CaseInsensitive) == 0;
        case Takes::Word: {
            QStringList all;
            for (const auto& [name, words] : column.words) {
                if (text.compare(words, Qt::CaseInsensitive) == 0 || text.compare(name, Qt::CaseInsensitive) == 0)
                    return name;
                all << words;
            }
            return refuse(u"must be "_s + all.join(u" or "_s));
        }
        case Takes::Matrix: {
            const QJsonArray all = numbersOf(text, u',');
            if (all.size() == 3)
                return QJsonArray{ all[0], 0.0, 0.0, 0.0, all[1], 0.0, 0.0, 0.0, all[2] };
            return all.size() == 9 ? QJsonValue(all)
                                   : refuse(u"must be Ixx, Iyy, Izz, or all nine numbers, row by row"_s);
        }
        case Takes::Moves: {
            QJsonArray moves;
            const QStringList parts = text.isEmpty() ? QStringList() : text.split(u';');
            for (const QString& part : parts) {
                const QJsonArray move = numbersOf(part, u':');
                if (move.size() != 2)
                    return refuse(u"must be time: target, with ; between two moves, such as 10: 30; 120: 0"_s);
                moves << move;
            }
            return moves;
        }
        case Takes::Vector: {
            const QJsonArray vector = numbersOf(text, u',');
            return vector.size() == 3 ? QJsonValue(vector) : refuse(u"must be three numbers, x, y, z"_s);
        }
    }
    return {};
}

double
TableEditor::number(int row, int column, double otherwise) const
{
    QString problem;
    return cellValue(row, column, &problem).toDouble(otherwise);
}

QJsonArray
TableEditor::entries(QString* problem) const
{
    problem->clear();
    QJsonArray entries;
    for (int row = 0; row < m_table->rowCount(); ++row) {
        QJsonObject holder;
        for (int k = 0; k < m_kind.columns.size(); ++k) {
            const QJsonValue read = cellValue(row, k, problem);
            if (!problem->isEmpty())
                return {};
            const QString& key = m_kind.columns[k].key;
            setValueAt(holder, u"entry"_s + (key.startsWith(u'[') ? key : u'.' + key), read);
        }
        entries << holder[u"entry"];
    }
    return entries;
}

} // namespace sms
