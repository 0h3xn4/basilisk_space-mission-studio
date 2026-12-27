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

#include "readouts.h"

#include "measures.h"
#include "number_field.h"

#include <QGridLayout>
#include <QJsonArray>
#include <QLabel>
#include <QPainter>
#include <QPainterPath>
#include <QPushButton>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kTight = kSpaceSmall / 2; // [px] between the lines
constexpr int kColumnGap = 16;          // [px] of a table
constexpr int kMarkSize = 16;           // [px]
constexpr int kFoldAfter = 4;           // notes that are shown before "Show n more"

QLabel*
label(const QString& text, const char* property = nullptr, const QString& value = {})
{
    auto* label = new QLabel(text);
    if (property != nullptr)
        label->setProperty(property, value);
    return label;
}

/// A number in the font whose figures have one width.
QLabel*
valueLabel(const QString& text, bool numeric)
{
    QLabel* value = label(text);
    if (numeric) {
        value->setFont(NumberField::theNumberFont());
        value->setProperty("smsNumeric", true);
    }
    value->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    value->setTextInteractionFlags(Qt::TextSelectableByMouse);
    return value;
}

bool
looksNumeric(const QString& text)
{
    qsizetype at = 0;
    while (at < text.size() && (text[at].isSpace() || u"-+\u2212"_s.contains(text[at])))
        ++at;
    return at < text.size() && (text[at].isDigit() || (text[at] == u'.' && at + 1 < text.size() && text[at + 1].isDigit()));
}

QGridLayout*
gridUnder(QWidget* widget, const QString& title, int gap)
{
    auto* all = new QVBoxLayout(widget);
    all->setContentsMargins(0, 0, 0, 0);
    all->setSpacing(kTight);
    QLabel* heading = label(title, "role", u"heading"_s);
    if (title.isEmpty())
        heading->hide(); // and no setVisible(true): without a parent it would be a window
    all->addWidget(heading);
    auto* grid = new QGridLayout;
    grid->setHorizontalSpacing(gap);
    grid->setVerticalSpacing(kTight);
    all->addLayout(grid);
    return grid;
}

/// The line under a sheet or a table.
void
noteUnder(QWidget* widget, const QString& note)
{
    QLabel* under = label(note, "role", u"caption"_s);
    under->setWordWrap(true);
    if (note.isEmpty())
        under->hide();
    widget->layout()->addWidget(under);
}

void
clear(QLayout* layout)
{
    while (QLayoutItem* item = layout->takeAt(0)) {
        if (QWidget* widget = item->widget()) {
            widget->hide(); // not drawn under the new ones until it is deleted
            widget->deleteLater();
        }
        delete item;
    }
}

/// Lucide's "info" or "triangle-alert" (ISC licence), in the label's colour.
class Mark : public QLabel
{
  public:
    explicit Mark(NoteList::Kind kind)
        : m_kind(kind)
    {
        setFixedSize(kMarkSize, kMarkSize);
        setProperty("tone", kind == NoteList::Kind::Warning ? "caution" : "secondary");
    }

  protected:
    void
    paintEvent(QPaintEvent*) override
    {
        QPainter painter(this);
        painter.setRenderHint(QPainter::Antialiasing);
        painter.scale(width() / 24.0, height() / 24.0);
        painter.setPen(QPen(palette().color(foregroundRole()), 2, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
        if (m_kind == NoteList::Kind::Warning) {
            QPainterPath sides(QPointF(21.73, 18));
            sides.lineTo(13.73, 4);
            sides.quadTo(12, 1.98, 10.25, 4);
            sides.lineTo(2.25, 18);
            sides.quadTo(1.98, 20.7, 4, 21);
            sides.lineTo(20, 21);
            sides.quadTo(22.4, 20.4, 21.73, 18);
            painter.drawPath(sides);
            painter.drawLine(12, 9, 12, 13);
            painter.drawPoint(12, 17);
        } else {
            painter.drawEllipse(2, 2, 20, 20);
            painter.drawLine(12, 16, 12, 12);
            painter.drawPoint(12, 8);
        }
    }

  private:
    NoteList::Kind m_kind;
};

} // namespace

ValueSheet::ValueSheet(const Look& look, QWidget* parent)
    : Readout(parent)
    , m_widest(look.widest)
    , m_grid(gridUnder(this, look.title, kSpaceMedium))
    , m_empty(label(look.empty, "tone", u"secondary"_s))
{
    m_grid->setColumnStretch(3, 1); // the values stay by their names
    layout()->addWidget(m_empty);
    if (look.empty.isEmpty())
        m_empty->hide();
    noteUnder(this, look.note);
}

void
ValueSheet::present(const QJsonValue& rows)
{
    clear(m_grid);
    m_empty->hide();
    setVisible(!rows.isNull());
    int line = 0;
    for (const QJsonValue& row : rows.toArray()) {
        QLabel* value = valueLabel(row[1].toString(), looksNumeric(row[1].toString()));
        if (m_widest > 0)
            value->setText(QFontMetrics(value->font()).elidedText(value->text(), Qt::ElideMiddle, m_widest));
        value->setToolTip(row[3].toString());
        m_grid->addWidget(label(row[0].toString(), "tone", u"secondary"_s), line, 0);
        m_grid->addWidget(value, line, 1);
        m_grid->addWidget(label(row[2].toString(), "tone", u"secondary"_s), line, 2);
        ++line;
    }
}

ValueTable::ValueTable(Look look, QWidget* parent)
    : Readout(parent)
    , m_look(std::move(look))
    , m_grid(gridUnder(this, m_look.title, kColumnGap))
{
    m_grid->setColumnStretch(static_cast<int>(m_look.headings.size()) + (m_look.open ? 1 : 0), 1);
    noteUnder(this, m_look.note);
}

void
ValueTable::present(const QJsonValue& rows)
{
    clear(m_grid);
    setVisible(!rows.toArray().isEmpty());
    const int columns = static_cast<int>(m_look.headings.size());
    const auto place = [this](QLabel* cell, int line, int column) {
        const bool number = m_look.numbers && column > 0;
        cell->setAlignment((number ? Qt::AlignRight : Qt::AlignLeft) | Qt::AlignVCenter);
        m_grid->addWidget(cell, line, column);
    };
    int line = 0;
    for (int column = 0; column < columns; ++column)
        place(label(m_look.headings[column], "role", u"caption"_s), line, column);
    for (const QJsonValue& row : rows.toArray()) {
        ++line;
        QLabel* name = label(row[0].toString(), "tone", u"secondary"_s);
        name->setTextInteractionFlags(Qt::TextSelectableByMouse);
        place(name, line, 0);
        for (int column = 1; column < columns; ++column) {
            QLabel* cell = valueLabel(row[column].toString(), m_look.numbers);
            cell->setWordWrap(column == m_look.wraps);
            place(cell, line, column);
        }
        if (!m_look.open)
            continue;
        const QString target = row[columns].toString();
        auto* open = new QPushButton(u"Go to"_s);
        open->setProperty("variant", "ghost");
        open->setToolTip(u"Show the field that sets it (%1)"_s.arg(target));
        open->setAccessibleName(u"Go to %1 of %2"_s.arg(row[1].toString(), row[0].toString()));
        connect(open, &QPushButton::clicked, this, [this, target] { m_look.open(target); });
        m_grid->addWidget(open, line, columns);
    }
}

NoteList::NoteList(Kind kind, QWidget* parent)
    : Readout(parent)
    , m_kind(kind)
    , m_lines(new QVBoxLayout(this))
    , m_more(new QPushButton)
{
    m_lines->setContentsMargins(0, 0, 0, 0);
    m_lines->setSpacing(kTight);
    m_more->setCheckable(true);
    m_more->setProperty("variant", "ghost");
    m_lines->addWidget(m_more, 0, Qt::AlignLeft);
    connect(m_more, &QPushButton::toggled, this, &NoteList::showRows);
    showRows(false);
}

void
NoteList::present(const QJsonValue& notes)
{
    for (QWidget* row : std::as_const(m_rows)) {
        row->hide();
        row->deleteLater();
    }
    m_rows.clear();
    for (const QJsonValue& note : notes.toArray()) {
        auto* row = new QWidget;
        auto* line = new QHBoxLayout(row);
        line->setContentsMargins(0, 0, 0, 0);
        line->setSpacing(kSpaceSmall);
        line->addWidget(new Mark(m_kind), 0, Qt::AlignTop);
        QLabel* text = label(note.toString());
        if (m_kind == Kind::Note)
            text->setProperty("tone", "secondary");
        text->setWordWrap(true);
        text->setTextInteractionFlags(Qt::TextSelectableByMouse);
        line->addWidget(text, 1);
        m_lines->insertWidget(static_cast<int>(m_rows.size()), row);
        m_rows << row;
    }
    const QSignalBlocker quiet(m_more);
    m_more->setChecked(false);
    showRows(false);
}

void
NoteList::showRows(bool all)
{
    for (qsizetype k = 0; k < m_rows.size(); ++k)
        m_rows[k]->setVisible(all || k < kFoldAfter);
    const qsizetype hidden = m_rows.size() - kFoldAfter;
    m_more->setVisible(hidden > 0);
    m_more->setText(all ? u"Show fewer"_s : u"Show %1 more"_s.arg(hidden));
    setVisible(!m_rows.isEmpty());
}

} // namespace sms
