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
// What edits one value of the record that is more than a number or a text: a list, a target.
#include "check_list.h"

#include "marks.h"
#include "measures.h"

#include <QEvent>
#include <QJsonArray>
#include <QLabel>
#include <QListWidget>
#include <QSignalBlocker>
#include <QStyledItemDelegate>
#include <QVBoxLayout>

namespace sms {

namespace {

class RowDelegate : public QStyledItemDelegate
{
  public:
    using QStyledItemDelegate::QStyledItemDelegate;

    QSize
    sizeHint(const QStyleOptionViewItem& option, const QModelIndex& index) const override
    {
        return QStyledItemDelegate::sizeHint(option, index).expandedTo(QSize(0, kRowHeight));
    }
};

} // namespace

CheckList::CheckList(const QString& nothing, const QString& unknown, QWidget* parent)
    : ListEditor(parent)
    , m_unknown(unknown)
    , m_list(new QListWidget)
    , m_nothing(new QLabel(nothing))
{
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->addWidget(m_list);
    all->addWidget(m_nothing);
    m_nothing->setObjectName("nothing");
    m_nothing->setProperty("role", "caption");
    m_nothing->setWordWrap(true);
    m_list->setObjectName("list");
    m_list->setProperty("role", "checklist");
    m_list->setProperty(kTold, true);
    m_list->setFrameShape(QFrame::NoFrame);
    m_list->setItemDelegate(new RowDelegate(m_list));
    m_list->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    m_list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    setFocusProxy(m_list);
    connect(m_list, &QListWidget::itemChanged, this, &CheckList::edited);
}

bool
CheckList::event(QEvent* event)
{
    if (event->type() == QEvent::ToolTipChange)
        m_list->setToolTip(toolTip());
    return ListEditor::event(event);
}

void
CheckList::add(const Choice& one, bool ticked)
{
    auto* item = new QListWidgetItem(one.text, m_list);
    item->setData(Qt::UserRole, one.value.toVariant());
    item->setToolTip(one.tip);
    item->setFlags(item->flags() | Qt::ItemIsUserCheckable);
    item->setCheckState(ticked ? Qt::Checked : Qt::Unchecked);
}

void
CheckList::fit()
{
    m_list->setFixedHeight(m_list->count() * std::max(kRowHeight, m_list->sizeHintForRow(0)) +
                           2 * m_list->frameWidth());
    m_list->setVisible(m_list->count() > 0);
    m_nothing->setVisible(m_list->count() == 0 && !m_nothing->text().isEmpty());
}

void
CheckList::setChoices(const QList<Choice>& choices)
{
    const QJsonArray ticked = entries(nullptr);
    const QSignalBlocker quiet(m_list);
    m_list->clear();
    for (const Choice& one : choices)
        add(one, ticked.contains(one.value));
    fit();
}

void
CheckList::setEntries(const QJsonArray& ticked)
{
    const QSignalBlocker quiet(m_list);
    QJsonArray offered;
    for (int row = 0; row < m_list->count(); ++row) {
        QListWidgetItem* item = m_list->item(row);
        offered << QJsonValue::fromVariant(item->data(Qt::UserRole));
        item->setCheckState(ticked.contains(offered.last()) ? Qt::Checked : Qt::Unchecked);
    }
    for (const QJsonValue& one : ticked)
        if (!m_unknown.isEmpty() && !offered.contains(one))
            add({ one, m_unknown.arg(one.toString()) }, true);
    fit();
}

QJsonArray
CheckList::entries(QString*) const
{
    QJsonArray ticked;
    for (int row = 0; row < m_list->count(); ++row)
        if (m_list->item(row)->checkState() == Qt::Checked)
            ticked << QJsonValue::fromVariant(m_list->item(row)->data(Qt::UserRole));
    return ticked;
}

} // namespace sms
