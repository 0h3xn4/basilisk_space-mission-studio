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

#include "flow_layout.h"

#include <QWidget>

#include <algorithm>
#include <utility>
#include <vector>

namespace sms {

FlowLayout::FlowLayout(QWidget* parent, int gap)
    : QLayout(parent)
    , m_gap(gap)
{
    setContentsMargins(0, 0, 0, 0);
}

FlowLayout::~FlowLayout()
{
    qDeleteAll(m_items);
}

void
FlowLayout::addItem(QLayoutItem* item)
{
    m_items << item;
    invalidate();
}

QLayoutItem*
FlowLayout::takeAt(int index)
{
    if (index < 0 || index >= m_items.size())
        return nullptr;
    m_heights.clear();
    return m_items.takeAt(index);
}

void
FlowLayout::invalidate()
{
    m_heights.clear();
    QLayout::invalidate();
}

int
FlowLayout::heightForWidth(int width) const
{
    auto known = m_heights.constFind(width);
    if (known == m_heights.constEnd())
        known = m_heights.insert(width, arrange(QRect(0, 0, width, 0), false));
    return *known;
}

void
FlowLayout::setGeometry(const QRect& rect)
{
    QLayout::setGeometry(rect);
    arrange(rect, true);
}

QSize
FlowLayout::minimumSize() const
{
    QSize size;
    for (const QLayoutItem* item : m_items)
        size = size.expandedTo(item->minimumSize());
    return size.grownBy(contentsMargins());
}

// The height [px] that the items take in the width of `rect`.
int
FlowLayout::arrange(const QRect& rect, bool place) const
{
    const QRect area = rect.marginsRemoved(contentsMargins());
    int x = area.x();
    int y = area.y();
    int line = 0; // [px] the height of this one
    std::vector<std::pair<QLayoutItem*, QRect>> here; // the items of this line and their places
    const auto putDown = [&here, &line, place] {
        for (const auto& [item, where] : here) // at the middle of the line, as gui/flow_layout.py
            if (place)
                item->setGeometry(where.translated(0, (line - where.height()) / 2));
        here.clear();
    };
    for (QLayoutItem* item : m_items) {
        if (item->isEmpty())
            continue;
        const QSize size = item->sizeHint();
        if (x > area.x() && x + size.width() > area.right() + 1) {
            putDown();
            x = area.x();
            y += line + m_gap;
            line = 0;
        }
        here.emplace_back(item, QRect(QPoint(x, y), size));
        x += size.width() + m_gap;
        line = std::max(line, size.height());
    }
    putDown();
    return y + line - rect.y() + contentsMargins().bottom();
}

} // namespace sms
