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
// The application's style sheet (spacemissionstudio/gui/theme/qss.py), read into rules that sms::SheetStyle draws with
// (decision CPP-11). It reads the part of Qt's style-sheet language that the sheet uses, and names what it cannot read.

#pragma once

#include <QBrush>
#include <QByteArray>
#include <QFont>
#include <QHash>
#include <QMargins>
#include <QStringList>

#include <array>
#include <functional>
#include <optional>
#include <vector>

namespace sms {

/// What a rule is about: the widget itself, or a part of it (`QTabBar::tab`).
enum class Part : quint8
{
    Widget,
    AddLine,
    AddPage,
    Branch,
    Chunk,
    Corner,
    DownArrow,
    DownButton,
    DropDown,
    Handle,
    Icon,
    Indicator,
    Item,
    MenuIndicator,
    Pane,
    Section,
    Separator,
    SubLine,
    SubPage,
    Tab,
    Title,
    UpArrow,
    UpButton,
    Count
};

/// The states a rule can ask for (`:hover`, `:!selected`), as bits.
enum State : quint32
{
    Hover = 1U << 0U,
    Pressed = 1U << 1U,
    Focus = 1U << 2U,
    Disabled = 1U << 3U,
    Checked = 1U << 4U,
    Indeterminate = 1U << 5U,
    Selected = 1U << 6U,
    Default = 1U << 7U,
    ReadOnly = 1U << 8U,
    Off = 1U << 9U,
    Horizontal = 1U << 10U,
    Vertical = 1U << 11U,
    Open = 1U << 12U,
    Closed = 1U << 13U,
    HasChildren = 1U << 14U,
    HasSiblings = 1U << 15U,
};

/// One side of a border.
struct Edge
{
    int width = 0; ///< [px]
    QColor colour;
    bool operator==(const Edge&) const = default;
};

/// What the rules give a widget, or a part of it, in one state. A length nothing gave is -1. All lengths in pixels.
struct Box
{
    bool any = false;       ///< a rule is about it
    bool hasBorder = false; ///< a rule gives its border, "none" too: the base style draws no frame of its own
    bool allSides = false;  ///< and one for all four sides of it
    bool hasBackground = false;
    QBrush background;
    std::array<Edge, 4> border; ///< left, top, right, bottom
    int radius = 0;
    QMargins margin;
    QMargins padding;
    std::optional<QColor> colour, selection, selectionText, grid;
    QString image;
    QSize size{ -1, -1 }, smallest{ -1, -1 }, largest{ -1, -1 };
    std::optional<int> left, top, right;
    Qt::Alignment position;      ///< where a part lies in its widget; none given: 0
    bool inMargin = false;       ///< a part's place counts from the widget's margin, not from its padding
    int fontPixels = -1;
    int fontWeight = -1;
    QString fontFamily;
    bool underline = false;
    int spacing = -1;
    int iconSize = -1;
    int popup = -1;
    std::optional<int> indent;
    Qt::Alignment textAlign;

    QMargins frame() const; ///< margin, border and padding together
    QRect borderRect(const QRect& all) const { return all.marginsRemoved(margin); }
    QRect paddingRect(const QRect& all) const;
    QRect contents(const QRect& all) const { return all.marginsRemoved(frame()); }
    /// The whole size around `contents`, at least and at most what the rules say of the contents.
    QSize around(QSize contents) const;
    bool hasFont() const { return fontPixels > 0 || fontWeight > 0 || !fontFamily.isEmpty() || underline; }
    /// `font` with what the rules say.
    QFont font(QFont font) const;
    bool draws() const { return hasBackground || hasBorder; }
};

/// `Type#id[name="value"]` of a selector.
struct Simple
{
    int type = -1; ///< an index in Sheet::types; -1: any
    QString id;
    struct Attribute
    {
        int name = 0; ///< an index in Sheet::attributes
        QString value;
        bool any = false; ///< `[name]`: whatever its value
    };
    std::vector<Attribute> attributes;
    bool childOnly = false; ///< its parent must match the one before, not just any ancestor
};

struct Rule
{
    std::vector<Simple> path; ///< the widget's own is the last
    Part part = Part::Widget;
    quint32 with = 0;
    quint32 without = 0;
    int weight = 0; ///< what the more particular selector wins by
    int block = 0;  ///< an index in Sheet::blocks
};

struct Sheet
{
    std::vector<Rule> rules; ///< in the order they are applied: a later one wins
    std::vector<std::vector<std::function<void(Box&)>>> blocks;
    QHash<QByteArray, int> types;
    std::vector<QByteArray> attributes;
    QStringList problems; ///< what could not be read
};

Sheet readSheet(const QString& text);

} // namespace sms
