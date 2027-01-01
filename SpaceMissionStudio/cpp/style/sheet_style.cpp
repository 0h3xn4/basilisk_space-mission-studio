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
#include "sheet_style.h"

#include <QtWidgets>

#include <QSvgRenderer>

#include <algorithm>

namespace sms {

namespace {

/// The states of `option` as a rule names them.
quint32
stateOf(const QStyleOption* option)
{
    const QStyle::State state = option->state;
    quint32 bits = 0;
    bits |= state & QStyle::State_Enabled ? (state & QStyle::State_MouseOver ? Hover : 0U) : Disabled;
    bits |= state & QStyle::State_HasFocus ? Focus : 0U;
    bits |= state & QStyle::State_Sunken ? Pressed : 0U;
    bits |= state & QStyle::State_On ? Checked : 0U;
    bits |= state & QStyle::State_NoChange ? Indeterminate : 0U;
    bits |= state & QStyle::State_Selected ? Selected : 0U;
    bits |= state & QStyle::State_ReadOnly ? ReadOnly : 0U;
    bits |= state & QStyle::State_Horizontal ? Horizontal : Vertical;
    return bits;
}

/// The field inside a spin box or a combo box, a scroll area's viewport, a combo box's popup frame: drawn by its owner.
bool
isPartOfAnother(const QWidget* widget)
{
    const QWidget* parent = widget->parentWidget();
    if (parent == nullptr) {
        return false;
    }
    if (qobject_cast<const QLineEdit*>(widget) != nullptr) {
        if (const auto* combo = qobject_cast<const QComboBox*>(parent)) {
            return combo->lineEdit() == widget;
        }
        return qobject_cast<const QAbstractSpinBox*>(parent) != nullptr;
    }
    if (const auto* area = qobject_cast<const QAbstractScrollArea*>(parent)) {
        return area->viewport() == widget;
    }
    return widget->inherits("QComboBoxPrivateContainer");
}

/// Whether Qt draws the widget's background through the style once asked to (WA_StyledBackground).
bool
hasBackgroundOfItsOwn(const QWidget* widget)
{
    return widget->metaObject() == &QWidget::staticMetaObject || qobject_cast<const QFrame*>(widget) != nullptr ||
           qobject_cast<const QMainWindow*>(widget) != nullptr || qobject_cast<const QDialog*>(widget) != nullptr ||
           qobject_cast<const QTabBar*>(widget) != nullptr;
}

QPalette
painted(QPalette palette, const Box& box, std::initializer_list<QPalette::ColorRole> roles)
{
    if (box.colour) {
        for (const QPalette::ColorRole role : roles) {
            palette.setColor(QPalette::All, role, *box.colour);
        }
    }
    return palette;
}

/// Where a part of `size` lies in `area`.
QRect
placed(const Box& box, const QRect& area, QSize size, Qt::Alignment otherwise, Qt::LayoutDirection direction)
{
    QRect rect = QStyle::alignedRect(direction, box.position ? box.position : otherwise, size, area);
    return rect.translated(box.left.value_or(0) - box.right.value_or(0), box.top.value_or(0));
}

/// The least length of a scroll bar's handle.
int
leastHandle(const Look& look, bool flat)
{
    const Box& handle = look.box(Part::Handle, flat ? Horizontal : Vertical);
    const QMargins frame = handle.frame();
    return flat ? std::max(handle.smallest.width(), 0) + frame.left() + frame.right()
                : std::max(handle.smallest.height(), 0) + frame.top() + frame.bottom();
}

constexpr int kMenuGap = 8;     ///< [px] between a menu entry's icon, words and shortcut
constexpr int kIconSide = 16;   ///< [px] a button's icon
constexpr int kIconGap = 4;     ///< [px] beside Qt's own 4 px between a button's icon and its text
constexpr int kOneLineField = 40; ///< [px] a field at most this tall holds one line of text
constexpr int kSpinButton = 16; ///< [px] room that Fusion keeps for a spin box's buttons, beside the sheet's own
constexpr int kSpinFrame = 3;   ///< [px] and for its frame

/// Keeps 8 px between a button's icon and its text, where Qt keeps 4: the icons draw themselves at the left of a wider
/// place. As theme.style.space_icon in Python. A size that the app chose itself stays.
void
spaceIcon(QAbstractButton* button)
{
    const auto* tool = qobject_cast<const QToolButton*>(button);
    const bool beside = tool != nullptr ? tool->toolButtonStyle() == Qt::ToolButtonTextBesideIcon
                                        : qobject_cast<const QPushButton*>(button) != nullptr && !button->text().isEmpty();
    if (beside && button->iconSize() == QSize(kIconSide, kIconSide)) {
        button->setIconSize(QSize(kIconSide + kIconGap, kIconSide));
    }
}

/// Puts a form label's text on the line of its field's: a form lays a label out at most 7/4 of its own height tall, so
/// its text stood 3 px above the value. A label of 4/7 of its one-line field's height gets the whole height of the row,
/// and never makes a row taller. As theme.style.level_label in Python.
void
levelLabel(QLabel* label)
{
    const QWidget* field = label->buddy();
    if (field == nullptr || label->wordWrap()) {
        return;
    }
    const int tall = field->sizeHint().height();
    const int least = (tall * 4 + 6) / 7;
    if (label->minimumHeight() < least && tall <= kOneLineField) {
        label->setMinimumHeight(least);
    }
}

QSize
sizeOf(const Box& box, QSize otherwise = { 0, 0 })
{
    return box.around(QSize(box.size.width() >= 0 ? box.size.width() : otherwise.width(),
                            box.size.height() >= 0 ? box.size.height() : otherwise.height()));
}

} // namespace

SheetStyle::SheetStyle()
  : QProxyStyle("Fusion")
{
}

SheetStyle::~SheetStyle() = default;

QStringList
SheetStyle::problems() const
{
    return m_looks ? m_looks->sheet().problems : QStringList();
}

void
SheetStyle::setSheet(const QString& sheet)
{
    // Only widgets that Qt has polished take the sheet on now; the others do as they are shown.
    std::vector<QPointer<QWidget>> shown;
    for (QWidget* widget : QApplication::allWidgets()) {
        if (m_worn.contains(widget)) {
            shown.emplace_back(widget);
        }
    }
    for (const auto& widget : shown) {
        if (widget) {
            takeOff(widget);
        }
    }
    for (Worn& worn : m_worn) {
        worn.look = nullptr;
    }
    m_images.clear();
    m_looks = sheet.isEmpty() ? nullptr : std::make_unique<Looks>(readSheet(sheet));
    for (const auto& widget : shown) {
        if (widget) {
            polish(widget);
            widget->update();
        }
    }
}

const Look*
SheetStyle::lookOf(const QWidget* widget) const
{
    if (widget == nullptr || !m_looks) {
        return nullptr;
    }
    if (const auto worn = m_worn.constFind(widget); worn != m_worn.cend() && worn->polished) {
        return worn->look;
    }
    // Asked about a widget that is not polished yet, whose name and properties may still change.
    return isPartOfAnother(widget) ? nullptr : m_looks->find(widget);
}

void
SheetStyle::polish(QWidget* widget)
{
    QProxyStyle::polish(widget);
    if (!m_worn.contains(widget)) {
        connect(widget, &QObject::destroyed, this, [this](QObject* gone) { m_worn.remove(gone); });
    } else {
        takeOff(widget);
    }
    Worn worn;
    worn.polished = true;
    if (m_looks && !isPartOfAnother(widget)) {
        worn.look = m_looks->find(widget);
    }
    m_worn[widget] = worn;
    if (worn.look != nullptr) {
        wear(widget, *worn.look, worn);
        if (const auto known = m_worn.find(widget); known != m_worn.end()) {
            *known = worn;
        }
        QEvent changed(QEvent::StyleChange);
        QCoreApplication::sendEvent(widget, &changed);
        widget->updateGeometry();
    }
    if (auto* button = qobject_cast<QAbstractButton*>(widget)) {
        spaceIcon(button);
    } else if (auto* label = qobject_cast<QLabel*>(widget)) {
        levelLabel(label);
    }
    const char kind = qobject_cast<QComboBox*>(widget) != nullptr ? 'c'
                      : qobject_cast<QDialog*>(widget) != nullptr ? 'd'
                      : widget->inherits("QTipLabel")             ? 't'
                                                                  : '\0';
    if (onPolished && kind != '\0') {
        onPolished(kind, widget);
    }
}

void
SheetStyle::unpolish(QWidget* widget)
{
    if (m_worn.contains(widget)) {
        takeOff(widget);
    }
    QProxyStyle::unpolish(widget);
}

/// Puts on what Qt itself reads from the widget: its font, colours, least size and background.
void
SheetStyle::wear(QWidget* widget, const Look& look, Worn& worn)
{
    quint32 state = 0;
    if (const auto* field = qobject_cast<const QLineEdit*>(widget)) {
        state |= field->isReadOnly() ? ReadOnly : 0U;
    }
    if (const auto* scroll = qobject_cast<const QScrollBar*>(widget)) {
        state |= scroll->orientation() == Qt::Horizontal ? Horizontal : Vertical;
    }
    const Box& box = look.box(Part::Widget, state);
    // A widget hands its font and colours on to those in it, and the sheet gives them to the widget alone: a group box
    // and a status bar, which hold others, have them put on as they are drawn. Only the colour of a status bar's
    // message is Qt's to draw; the labels beside it have one of their own.
    const auto* bar = qobject_cast<const QStatusBar*>(widget);
    const bool holds = qobject_cast<QGroupBox*>(widget) != nullptr || bar != nullptr;
    if (box.hasFont() && !holds) {
        worn.fontBefore = widget->testAttribute(Qt::WA_SetFont) ? widget->font() : QFont();
        widget->setFont(box.font(widget->font()));
        worn.fontGiven = widget->font();
    }
    if (box.colour && (!holds || bar != nullptr)) {
        worn.paletteBefore = widget->testAttribute(Qt::WA_SetPalette) ? widget->palette() : QPalette();
        // Only the colours of the sheet: a copy of all the others would keep them when the app's palette changes.
        QPalette palette = *worn.paletteBefore;
        for (const QPalette::ColorGroup group : { QPalette::Active, QPalette::Inactive, QPalette::Disabled }) {
            const Box& shown = look.box(Part::Widget, state | (group == QPalette::Disabled ? Disabled : 0U));
            const QColor colour = shown.colour.value_or(*box.colour);
            palette.setColor(group, QPalette::WindowText, colour);
            if (bar == nullptr) {
                palette.setColor(group, QPalette::Text, colour);
                palette.setColor(group, QPalette::ButtonText, colour);
                palette.setColor(group, widget->foregroundRole(), colour);
            }
        }
        widget->setPalette(palette);
        worn.paletteGiven = widget->palette();
    }
    const auto length = [](int content, int frame) { return content >= 0 ? content + frame : -1; };
    const QMargins frame = box.frame();
    const QSize smallest(length(box.smallest.width(), frame.left() + frame.right()),
                         length(box.smallest.height(), frame.top() + frame.bottom()));
    if (smallest != QSize(-1, -1)) {
        worn.smallestBefore = widget->minimumSize();
        widget->setMinimumSize(smallest.width() >= 0 ? smallest.width() : widget->minimumWidth(),
                               smallest.height() >= 0 ? smallest.height() : widget->minimumHeight());
        worn.smallestGiven = widget->minimumSize();
    }
    if (box.largest.height() >= 0) {
        worn.largestBefore = widget->maximumSize();
        widget->setMaximumHeight(box.largest.height() + frame.top() + frame.bottom());
        worn.largestGiven = widget->maximumSize();
    }
    if (box.indent) {
        if (auto* label = qobject_cast<QLabel*>(widget)) {
            label->setIndent(*box.indent);
        }
    }
    if (look.asks(Hover) && !widget->testAttribute(Qt::WA_Hover)) {
        widget->setAttribute(Qt::WA_Hover);
        worn.hover = true;
    }
    if (box.any && hasBackgroundOfItsOwn(widget) && !widget->testAttribute(Qt::WA_StyledBackground)) {
        widget->setAttribute(Qt::WA_StyledBackground);
        worn.styledBackground = true;
    }
    if (box.hasBackground) { // the box is drawn instead, with its round corners
        auto* area = qobject_cast<QAbstractScrollArea*>(widget);
        QWidget* filling = area != nullptr ? area->viewport() : widget;
        if (filling != nullptr && filling->autoFillBackground()) {
            filling->setAutoFillBackground(false);
            worn.cleared = filling;
        }
    }
}

void
SheetStyle::takeOff(QWidget* widget)
{
    // A copy: each change below is an event to the widget, which may polish others and so move what m_worn holds.
    const Worn worn = m_worn.value(widget);
    m_worn[widget] = Worn{};
    // What the app itself changed since stays.
    if (worn.fontGiven && widget->font() == *worn.fontGiven) {
        widget->setFont(*worn.fontBefore);
    }
    // The colours that the sheet did not give may have followed the app's palette meanwhile.
    if (worn.paletteGiven && widget->palette().resolveMask() == worn.paletteGiven->resolveMask() &&
        widget->palette().color(QPalette::WindowText) == worn.paletteGiven->color(QPalette::WindowText)) {
        widget->setPalette(*worn.paletteBefore);
    }
    if (worn.smallestGiven && widget->minimumSize() == *worn.smallestGiven) {
        widget->setMinimumSize(*worn.smallestBefore);
    }
    if (worn.largestGiven && widget->maximumSize() == *worn.largestGiven) {
        widget->setMaximumSize(*worn.largestBefore);
    }
    if (worn.hover) {
        widget->setAttribute(Qt::WA_Hover, false);
    }
    if (worn.styledBackground) {
        widget->setAttribute(Qt::WA_StyledBackground, false);
    }
    if (worn.cleared) {
        worn.cleared->setAutoFillBackground(true);
    }
}

QIcon
SheetStyle::standardIcon(StandardPixmap which, const QStyleOption* option, const QWidget* widget) const
{
    const auto icon = m_icons.constFind(which);
    return icon != m_icons.cend() ? *icon : QProxyStyle::standardIcon(which, option, widget);
}

// ---- boxes -----------------------------------------------------------------------------------------------------------

void
SheetStyle::drawImage(const Box& box, QPainter* painter, const QRect& rect) const
{
    if (box.image.isEmpty() || rect.isEmpty()) {
        return;
    }
    // As large as it fits: the icons are square.
    const int side = std::min(rect.width(), rect.height());
    const double ratio = painter->device()->devicePixelRatio();
    const QString key = QString("%1 %2 %3").arg(box.image).arg(side).arg(ratio);
    QPixmap& picture = m_images[key];
    if (picture.isNull()) {
        picture = QPixmap(QSize(side, side) * ratio);
        picture.fill(Qt::transparent);
        QPainter on(&picture);
        QSvgRenderer(box.image).render(&on);
        on.end();
        picture.setDevicePixelRatio(ratio);
    }
    painter->drawPixmap(QStyle::alignedRect(Qt::LeftToRight, Qt::AlignCenter, QSize(side, side), rect).topLeft(), picture);
}

void
SheetStyle::drawBox(const Box& box, QPainter* painter, const QRect& all) const
{
    const QRect rect = box.borderRect(all);
    if (rect.isEmpty()) {
        return;
    }
    const auto& sides = box.border;
    const bool even = std::all_of(sides.begin(), sides.end(), [&](const Edge& edge) { return edge == sides[0]; });
    const bool fills = box.hasBackground && (box.background.gradient() != nullptr || box.background.color().alpha() > 0);
    // A corner rounder than its side is half long is not drawn round at all, as in Qt's own style-sheet style.
    const double radius = 2 * box.radius <= std::min(rect.width(), rect.height()) ? box.radius : 0;
    if (radius > 0 && (even || fills)) {
        painter->save();
        painter->setRenderHint(QPainter::Antialiasing);
        painter->setPen(Qt::NoPen);
        const bool edged = even && sides[0].width > 0 && sides[0].colour.alpha() > 0;
        if (fills) { // under half of the border, so that nothing shines through at its outside
            const double in = even ? sides[0].width / 2.0 : 0.0;
            painter->setBrush(box.background);
            painter->drawRoundedRect(QRectF(rect).adjusted(in, in, -in, -in), radius - in, radius - in);
        }
        if (edged) {
            const double half = sides[0].width / 2.0;
            painter->setBrush(Qt::NoBrush);
            painter->setPen(QPen(sides[0].colour, sides[0].width));
            painter->drawRoundedRect(QRectF(rect).adjusted(half, half, -half, -half), radius - half, radius - half);
        }
        painter->restore();
        if (even) {
            return;
        }
    } else if (fills) {
        painter->fillRect(rect, box.background);
    }
    const auto fill = [&](const QRect& side, const Edge& edge) {
        if (edge.width > 0 && edge.colour.alpha() > 0) {
            painter->fillRect(side, edge.colour);
        }
    };
    fill(QRect(rect.left(), rect.top(), sides[0].width, rect.height()), sides[0]);
    fill(QRect(rect.right() + 1 - sides[2].width, rect.top(), sides[2].width, rect.height()), sides[2]);
    const QRect between = rect.adjusted(sides[0].width, 0, -sides[2].width, 0);
    fill(QRect(between.left(), rect.top(), between.width(), sides[1].width), sides[1]);
    fill(QRect(between.left(), rect.bottom() + 1 - sides[3].width, between.width(), sides[3].width), sides[3]);
}

void
SheetStyle::drawPrimitive(PrimitiveElement element,
                          const QStyleOption* option,
                          QPainter* painter,
                          const QWidget* widget) const
{
    const Look* look = lookOf(widget);
    if (look == nullptr) {
        if (widget != nullptr && m_looks && (element == PE_PanelLineEdit || element == PE_FrameLineEdit) &&
            isPartOfAnother(widget)) {
            return;
        }
        QProxyStyle::drawPrimitive(element, option, painter, widget);
        return;
    }
    const quint32 state = stateOf(option);
    const Box& own = look->box(Part::Widget, state);
    const auto part = [&](Part which) {
        const bool drawn = look->has(which);
        if (drawn) {
            const Box& box = look->box(which, state);
            drawBox(box, painter, option->rect);
            drawImage(box, painter, box.contents(option->rect));
        }
        return drawn;
    };
    switch (element) {
        case PE_Widget:
            if (own.draws()) {
                drawBox(own, painter, option->rect);
            }
            return;
        case PE_PanelLineEdit:
        case PE_PanelMenu:
        case PE_PanelMenuBar:
        case PE_PanelTipLabel:
            if (own.draws()) {
                drawBox(own, painter, option->rect);
                return;
            }
            break;
        case PE_PanelStatusBar:
            drawBox(own, painter, option->rect);
            painter->setFont(own.font(painter->font()));
            return;
        case PE_FrameLineEdit:
        case PE_FrameMenu:
        case PE_Frame:
        case PE_FrameStatusBarItem:
        case PE_FrameFocusRect:
            if (own.hasBorder || own.hasBackground || look->box(Part::Item).hasBorder || look->has(Part::Indicator)) {
                return;
            }
            break;
        case PE_FrameTabWidget:
            if (part(Part::Pane)) {
                return;
            }
            break;
        case PE_FrameTabBarBase:
            return;
        case PE_IndicatorCheckBox:
        case PE_IndicatorRadioButton:
        case PE_IndicatorItemViewItemCheck:
            if (part(Part::Indicator)) {
                return;
            }
            break;
        case PE_IndicatorToolBarSeparator:
            if (part(Part::Separator)) {
                return;
            }
            break;
        case PE_PanelScrollAreaCorner:
            if (part(Part::Corner)) {
                return;
            }
            break;
        case PE_PanelItemViewRow:
            if (const Box& box = look->box(Part::Item, state); box.hasBackground) { // beside the item, as a tree's indent
                painter->fillRect(option->rect, box.background);
            }
            return;
        case PE_PanelItemViewItem:
            if (look->has(Part::Item)) {
                const auto* item = qstyleoption_cast<const QStyleOptionViewItem*>(option);
                if (item != nullptr && item->backgroundBrush.style() != Qt::NoBrush) {
                    painter->fillRect(option->rect, item->backgroundBrush);
                }
                drawBox(look->box(Part::Item, state), painter, option->rect);
                return;
            }
            break;
        case PE_IndicatorBranch:
            if (look->has(Part::Branch)) {
                quint32 of = option->state & State_Open ? Open : Closed;
                of |= option->state & State_Children ? HasChildren : 0U;
                of |= option->state & State_Sibling ? HasSiblings : 0U;
                drawImage(look->box(Part::Branch, of), painter, option->rect);
                return;
            }
            break;
        default:
            break;
    }
    QProxyStyle::drawPrimitive(element, option, painter, widget);
}

// ---- controls -------------------------------------------------------------------------------------------------------

bool
SheetStyle::drawMenuItem(const Look& look, const QStyleOption* option, QPainter* painter, const QWidget* widget) const
{
    const auto* item = qstyleoption_cast<const QStyleOptionMenuItem*>(option);
    if (item == nullptr || !look.has(Part::Item)) {
        return false;
    }
    if (item->menuItemType == QStyleOptionMenuItem::Separator) {
        const Box& line = look.box(Part::Separator);
        const int height = sizeOf(line).height();
        drawBox(line, painter, QRect(option->rect.left(), option->rect.center().y() - height / 2, option->rect.width(), height));
        return true;
    }
    const Box& box = look.box(Part::Item, stateOf(option));
    drawBox(box, painter, option->rect);
    const bool enabled = option->state & State_Enabled;
    const QRect inside = box.contents(option->rect);
    painter->save();
    painter->setFont(box.font(item->font));
    // The column of icons and ticks, as wide as the menu needs, then the words, then the shortcut or the arrow.
    const int iconSide = proxy()->pixelMetric(PM_SmallIconSize, option, widget);
    const bool ticked = item->checkType != QStyleOptionMenuItem::NotCheckable;
    const int column = item->maxIconWidth > 0 || item->menuHasCheckableItems ? std::max(item->maxIconWidth, iconSide) : 0;
    const QRect iconRect = visualRect(
      option->direction, inside, QRect(inside.left(), inside.center().y() + 1 - iconSide / 2, iconSide, iconSide));
    if (!item->icon.isNull()) {
        const QIcon::Mode mode = !enabled ? QIcon::Disabled : option->state & State_Selected ? QIcon::Active : QIcon::Normal;
        item->icon.paint(painter, iconRect, Qt::AlignCenter, mode, item->checked ? QIcon::On : QIcon::Off);
    } else if (ticked && item->checked) {
        QStyleOptionButton tick;
        tick.initFrom(widget);
        tick.rect = iconRect;
        tick.state = option->state | State_On;
        tick.palette = option->palette;
        tick.palette.setColor(QPalette::Text, option->palette.color(QPalette::ButtonText));
        QProxyStyle::drawPrimitive(PE_IndicatorMenuCheckMark, &tick, painter, widget);
    }
    const QPalette palette = painted(option->palette, box, { QPalette::Text, QPalette::ButtonText });
    const QRect words = visualRect(option->direction, inside, inside.adjusted(column > 0 ? column + kMenuGap : 0, 0, 0, 0));
    const int how = Qt::AlignVCenter | Qt::TextShowMnemonic | Qt::TextDontClip | Qt::TextSingleLine |
                    (proxy()->styleHint(SH_UnderlineShortcut, option, widget, nullptr) ? 0 : Qt::TextHideMnemonic);
    const QString text = item->text.section('\t', 0, 0);
    const QString shortcut = item->text.section('\t', 1);
    QProxyStyle::drawItemText(painter, words, how | Qt::AlignLeading, palette, enabled, text, QPalette::Text);
    if (!shortcut.isEmpty()) {
        QProxyStyle::drawItemText(painter, words, how | Qt::AlignTrailing, palette, enabled, shortcut, QPalette::Text);
    }
    if (item->menuItemType == QStyleOptionMenuItem::SubMenu) {
        QStyleOptionMenuItem arrow = *item;
        const int side = iconSide / 2;
        arrow.rect = visualRect(option->direction,
                                option->rect,
                                QRect(option->rect.right() - side - 8, option->rect.center().y() - side / 2, side, side));
        QProxyStyle::drawPrimitive(
          option->direction == Qt::RightToLeft ? PE_IndicatorArrowLeft : PE_IndicatorArrowRight, &arrow, painter, widget);
    }
    painter->restore();
    return true;
}

void
SheetStyle::drawControl(ControlElement element, const QStyleOption* option, QPainter* painter, const QWidget* widget) const
{
    const Look* look = lookOf(widget);
    if (look == nullptr) {
        QProxyStyle::drawControl(element, option, painter, widget);
        return;
    }
    quint32 state = stateOf(option);
    const Box& own = look->box(Part::Widget, state);
    switch (element) {
        case CE_PushButton:
            proxy()->drawControl(CE_PushButtonBevel, option, painter, widget);
            proxy()->drawControl(CE_PushButtonLabel, option, painter, widget);
            return;
        case CE_PushButtonBevel:
            if (const auto* button = qstyleoption_cast<const QStyleOptionButton*>(option)) {
                state |= button->features & QStyleOptionButton::DefaultButton ? Default : 0U;
                drawBox(look->box(Part::Widget, state), painter, option->rect);
                if (button->features & QStyleOptionButton::HasMenu && look->has(Part::MenuIndicator)) {
                    const Box& mark = look->box(Part::MenuIndicator, state);
                    const QRect area = look->box(Part::Widget).paddingRect(option->rect);
                    drawImage(mark, painter, placed(mark, area, sizeOf(mark), Qt::AlignRight | Qt::AlignVCenter, option->direction));
                } else if (button->features & QStyleOptionButton::HasMenu) {
                    QStyleOptionButton arrow = *button;
                    const int side = proxy()->pixelMetric(PM_MenuButtonIndicator, button, widget);
                    const QRect inside = look->box(Part::Widget).contents(option->rect);
                    arrow.rect = visualRect(option->direction,
                                            option->rect,
                                            QRect(inside.right() - side, inside.y(), side, inside.height()));
                    QProxyStyle::drawPrimitive(PE_IndicatorArrowDown, &arrow, painter, widget);
                }
                return;
            }
            break;
        case CE_PushButtonLabel:
            if (const auto* button = qstyleoption_cast<const QStyleOptionButton*>(option)) {
                state |= button->features & QStyleOptionButton::DefaultButton ? Default : 0U;
                const Box& box = look->box(Part::Widget, state);
                QStyleOptionButton label = *button;
                label.rect = box.contents(option->rect);
                label.palette = painted(option->palette, box, { QPalette::ButtonText });
                painter->save();
                painter->setFont(box.font(painter->font()));
                QProxyStyle::drawControl(element, &label, painter, widget);
                painter->restore();
                return;
            }
            break;
        case CE_ToolButtonLabel:
            if (const auto* button = qstyleoption_cast<const QStyleOptionToolButton*>(option)) {
                const Box& box = look->box(Part::Widget, state);
                QStyleOptionToolButton label = *button;
                label.font = box.font(button->font);
                label.palette = painted(option->palette, box, { QPalette::ButtonText });
                QProxyStyle::drawControl(element, &label, painter, widget);
                return;
            }
            break;
        case CE_CheckBox:
        case CE_RadioButton:
            if (const auto* button = qstyleoption_cast<const QStyleOptionButton*>(option)) {
                const Box& box = look->box(Part::Widget, state);
                const bool round = element == CE_RadioButton;
                drawBox(box, painter, option->rect);
                QStyleOptionButton inside = *button;
                inside.rect = subElementRect(round ? SE_RadioButtonIndicator : SE_CheckBoxIndicator, option, widget);
                proxy()->drawPrimitive(round ? PE_IndicatorRadioButton : PE_IndicatorCheckBox, &inside, painter, widget);
                inside.rect = subElementRect(round ? SE_RadioButtonContents : SE_CheckBoxContents, option, widget);
                inside.palette = painted(option->palette, box, { QPalette::WindowText });
                QProxyStyle::drawControl(round ? CE_RadioButtonLabel : CE_CheckBoxLabel, &inside, painter, widget);
                return;
            }
            break;
        case CE_ComboBoxLabel:
            if (const auto* combo = qstyleoption_cast<const QStyleOptionComboBox*>(option)) {
                const Box& box = look->box(Part::Widget, state);
                const QRect field = proxy()->subControlRect(CC_ComboBox, combo, SC_ComboBoxEditField, widget);
                painter->save();
                painter->setClipRect(field);
                QRect words = field;
                if (!combo->currentIcon.isNull()) {
                    const QRect iconRect = alignedRect(option->direction,
                                                       Qt::AlignLeft | Qt::AlignVCenter,
                                                       combo->iconSize,
                                                       field);
                    combo->currentIcon.paint(
                      painter, iconRect, Qt::AlignCenter, option->state & State_Enabled ? QIcon::Normal : QIcon::Disabled);
                    words = visualRect(option->direction, field, field.adjusted(combo->iconSize.width() + 4, 0, 0, 0));
                }
                if (!combo->currentText.isEmpty() && !combo->editable) {
                    QProxyStyle::drawItemText(painter,
                                              words,
                                              visualAlignment(option->direction, Qt::AlignLeft | Qt::AlignVCenter),
                                              painted(option->palette, box, { QPalette::ButtonText }),
                                              option->state & State_Enabled,
                                              combo->currentText,
                                              QPalette::ButtonText);
                }
                painter->restore();
                return;
            }
            break;
        case CE_ShapedFrame:
            if (look->box(Part::Widget, state).hasBorder || look->box(Part::Widget, state).hasBackground) {
                if (!widget->testAttribute(Qt::WA_StyledBackground)) {
                    drawBox(look->box(Part::Widget, state), painter, option->rect);
                }
                return;
            }
            break;
        case CE_Header:
            if (const auto* header = qstyleoption_cast<const QStyleOptionHeader*>(option);
                header != nullptr && look->has(Part::Section)) {
                proxy()->drawControl(CE_HeaderSection, option, painter, widget);
                QStyleOptionHeaderV2 inside;
                if (const auto* newer = qstyleoption_cast<const QStyleOptionHeaderV2*>(option)) {
                    inside = *newer;
                } else {
                    static_cast<QStyleOptionHeader&>(inside) = *header;
                }
                inside.rect = subElementRect(SE_HeaderLabel, option, widget);
                proxy()->drawControl(CE_HeaderLabel, &inside, painter, widget);
                if (header->sortIndicator != QStyleOptionHeader::None) {
                    inside.rect = subElementRect(SE_HeaderArrow, option, widget);
                    proxy()->drawPrimitive(PE_IndicatorHeaderArrow, &inside, painter, widget);
                }
                return;
            }
            break;
        case CE_HeaderSection:
            if (look->has(Part::Section)) {
                drawBox(look->box(Part::Section, state), painter, option->rect);
                return;
            }
            break;
        case CE_HeaderLabel:
            if (const auto* header = qstyleoption_cast<const QStyleOptionHeader*>(option);
                header != nullptr && look->has(Part::Section)) {
                const Box& box = look->box(Part::Section, state);
                QStyleOptionHeaderV2 label;
                if (const auto* newer = qstyleoption_cast<const QStyleOptionHeaderV2*>(option)) {
                    label = *newer;
                } else {
                    static_cast<QStyleOptionHeader&>(label) = *header;
                }
                label.palette = painted(option->palette, box, { QPalette::ButtonText });
                painter->save();
                painter->setFont(box.font(painter->font()));
                QProxyStyle::drawControl(element, &label, painter, widget);
                painter->restore();
                return;
            }
            break;
        case CE_HeaderEmptyArea:
            if (look->box(Part::Widget).hasBackground) {
                return;
            }
            break;
        case CE_TabBarTabShape:
            if (look->has(Part::Tab)) {
                drawBox(look->box(Part::Tab, state), painter, option->rect);
                return;
            }
            break;
        case CE_TabBarTabLabel:
            if (const auto* tab = qstyleoption_cast<const QStyleOptionTab*>(option); tab != nullptr && look->has(Part::Tab)) {
                const Box& box = look->box(Part::Tab, state);
                QStyleOptionTab label = *tab;
                label.state &= ~State_HasFocus;
                label.palette = painted(option->palette, box, { QPalette::WindowText, QPalette::ButtonText });
                painter->save();
                painter->setFont(box.font(painter->font()));
                QProxyStyle::drawControl(element, &label, painter, widget);
                painter->restore();
                return;
            }
            break;
        case CE_MenuItem:
            if (drawMenuItem(*look, option, painter, widget)) {
                return;
            }
            break;
        case CE_MenuBarItem:
            if (const auto* item = qstyleoption_cast<const QStyleOptionMenuItem*>(option);
                item != nullptr && look->has(Part::Item)) {
                const Box& bar = look->box(Part::Widget, state);
                painter->fillRect(option->rect, bar.background);
                painter->fillRect(QRect(option->rect.left(), widget->height() - bar.border[3].width,
                                        option->rect.width(), bar.border[3].width) & option->rect,
                                  bar.border[3].colour);
                const Box& box = look->box(Part::Item, state);
                drawBox(box, painter, option->rect);
                const int how = Qt::AlignCenter | Qt::TextShowMnemonic | Qt::TextDontClip | Qt::TextSingleLine |
                                (proxy()->styleHint(SH_UnderlineShortcut, option, widget, nullptr) ? 0 : Qt::TextHideMnemonic);
                QProxyStyle::drawItemText(painter,
                                          option->rect,
                                          how,
                                          painted(option->palette, box, { QPalette::ButtonText }),
                                          option->state & State_Enabled,
                                          item->text,
                                          QPalette::ButtonText);
                return;
            }
            break;
        case CE_MenuBarEmptyArea:
            if (own.draws()) { // clipped to what the entries leave free
                drawBox(own, painter, widget->rect());
                return;
            }
            break;
        case CE_MenuEmptyArea:
            if (look->box(Part::Widget).hasBackground) {
                return;
            }
            break;
        case CE_ProgressBar:
        case CE_ProgressBarGroove:
            if (element == CE_ProgressBar) {
                break;
            }
            drawBox(look->box(Part::Widget, state), painter, option->rect);
            return;
        case CE_ProgressBarContents:
            if (const auto* bar = qstyleoption_cast<const QStyleOptionProgressBar*>(option);
                bar != nullptr && look->has(Part::Chunk)) {
                const Box& chunk = look->box(Part::Chunk, state);
                const QRect rect = option->rect;
                if (bar->minimum == bar->maximum) { // busy, for an unknown time: a piece that wanders
                    const int width = std::max(rect.width() / 4, 8);
                    const int travel = std::max(rect.width() - width, 1);
                    const auto now = static_cast<int>(QTime::currentTime().msecsSinceStartOfDay() / 8 % (2 * travel));
                    drawBox(chunk, painter, QRect(rect.left() + (now < travel ? now : 2 * travel - now), rect.top(), width, rect.height()));
                    if (widget != nullptr && widget->isVisible()) {
                        QTimer::singleShot(33, widget, [shown = QPointer<QWidget>(const_cast<QWidget*>(widget))] { // [ms]
                            if (shown) {
                                shown->update();
                            }
                        });
                    }
                    return;
                }
                const double share = std::clamp((static_cast<double>(bar->progress) - bar->minimum) /
                                                  (static_cast<double>(bar->maximum) - bar->minimum),
                                                0.0,
                                                1.0);
                const QRect done(rect.left(), rect.top(), static_cast<int>(share * rect.width()), rect.height());
                drawBox(chunk, painter, visualRect(option->direction, rect, done));
                return;
            }
            break;
        case CE_ProgressBarLabel:
            if (const auto* bar = qstyleoption_cast<const QStyleOptionProgressBar*>(option); bar != nullptr && bar->textVisible) {
                const Box& box = look->box(Part::Widget, state);
                QProxyStyle::drawItemText(painter,
                                          option->rect,
                                          Qt::AlignCenter | Qt::TextSingleLine,
                                          painted(option->palette, box, { QPalette::Text }),
                                          option->state & State_Enabled,
                                          bar->text,
                                          QPalette::Text);
            }
            return;
        case CE_ItemViewItem:
            if (const auto* item = qstyleoption_cast<const QStyleOptionViewItem*>(option);
                item != nullptr && look->has(Part::Item)) {
                const Box& box = look->box(Part::Item, state);
                QStyleOptionViewItem shown = *item;
                shown.palette = painted(item->palette,
                                        box,
                                        { option->state & State_Selected ? QPalette::HighlightedText : QPalette::Text });
                shown.state &= ~State_HasFocus;
                QProxyStyle::drawControl(element, &shown, painter, widget);
                return;
            }
            break;
        case CE_Splitter:
            if (look->has(Part::Handle)) {
                drawBox(look->box(Part::Handle, state), painter, option->rect);
                return;
            }
            break;
        case CE_ToolBar:
            drawBox(look->box(Part::Widget, state), painter, option->rect);
            return;
        case CE_DockWidgetTitle:
            if (const auto* dock = qstyleoption_cast<const QStyleOptionDockWidget*>(option);
                dock != nullptr && look->has(Part::Title)) {
                const Box& box = look->box(Part::Title, state);
                drawBox(box, painter, option->rect);
                QProxyStyle::drawItemText(painter,
                                          proxy()->subElementRect(SE_DockWidgetTitleBarText, option, widget),
                                          Qt::AlignLeft | Qt::AlignVCenter | Qt::TextShowMnemonic,
                                          painted(option->palette, box, { QPalette::WindowText }),
                                          option->state & State_Enabled,
                                          dock->title,
                                          QPalette::WindowText);
                return;
            }
            break;
        default:
            break;
    }
    QProxyStyle::drawControl(element, option, painter, widget);
}

void
SheetStyle::drawToolButton(const Look& look,
                           const QStyleOptionComplex* option,
                           QPainter* painter,
                           const QWidget* widget) const
{
    const auto* button = qstyleoption_cast<const QStyleOptionToolButton*>(option);
    if (button == nullptr) {
        QProxyStyle::drawComplexControl(CC_ToolButton, option, painter, widget);
        return;
    }
    const Box& box = look.box(Part::Widget, stateOf(option));
    drawBox(box, painter, option->rect);
    QStyleOptionToolButton label = *button;
    label.rect = box.contents(proxy()->subControlRect(CC_ToolButton, option, SC_ToolButton, widget));
    proxy()->drawControl(CE_ToolButtonLabel, &label, painter, widget);
    const bool ofItsOwn = button->features & QStyleOptionToolButton::MenuButtonPopup;
    if (ofItsOwn) {
        label.rect = proxy()->subControlRect(CC_ToolButton, option, SC_ToolButtonMenu, widget);
        QProxyStyle::drawPrimitive(PE_IndicatorArrowDown, &label, painter, widget);
    } else if (button->features & QStyleOptionToolButton::HasMenu) {
        const Box& mark = look.box(Part::MenuIndicator, stateOf(option));
        const QRect area = box.paddingRect(option->rect);
        drawImage(mark, painter, placed(mark, area, sizeOf(mark), Qt::AlignRight | Qt::AlignVCenter, option->direction));
    }
}

void
SheetStyle::drawSpinBox(const Look& look, const QStyleOptionComplex* option, QPainter* painter) const
{
    const quint32 state = stateOf(option);
    const Box& box = look.box(Part::Widget, state);
    drawBox(box, painter, option->rect);
    const auto* spin = qstyleoption_cast<const QStyleOptionSpinBox*>(option);
    if (spin == nullptr || spin->buttonSymbols == QAbstractSpinBox::NoButtons) {
        return;
    }
    const auto arrow = [&](SubControl control, Part which, QAbstractSpinBox::StepEnabledFlag can) {
        const QRect button = *partRect(look, CC_SpinBox, option, control, nullptr);
        const Box& mark = look.box(which, state | (spin->stepEnabled & can ? 0U : Off));
        drawImage(mark, painter, placed(mark, button, sizeOf(mark), Qt::AlignCenter, option->direction));
    };
    arrow(SC_SpinBoxUp, Part::UpArrow, QAbstractSpinBox::StepUpEnabled);
    arrow(SC_SpinBoxDown, Part::DownArrow, QAbstractSpinBox::StepDownEnabled);
}

void
SheetStyle::drawScrollBar(const Look& look,
                          const QStyleOptionComplex* option,
                          QPainter* painter,
                          const QWidget* widget) const
{
    const quint32 state = stateOf(option);
    drawBox(look.box(Part::Widget, state), painter, option->rect);
    const auto* bar = qstyleoption_cast<const QStyleOptionSlider*>(option);
    if (bar == nullptr || bar->minimum == bar->maximum) {
        return;
    }
    const bool under = option->activeSubControls & SC_ScrollBarSlider;
    const Box& handle = look.box(Part::Handle, under ? state : state & ~(Hover | Pressed));
    drawBox(handle, painter, proxy()->subControlRect(CC_ScrollBar, option, SC_ScrollBarSlider, widget));
}

void
SheetStyle::drawGroupBox(const Look& look,
                         const QStyleOptionComplex* option,
                         QPainter* painter,
                         const QWidget* widget) const
{
    const auto* group = qstyleoption_cast<const QStyleOptionGroupBox*>(option);
    if (group == nullptr) {
        return;
    }
    const quint32 state = stateOf(option);
    const Box& box = look.box(Part::Widget, state);
    drawBox(box, painter, option->rect);
    if (group->subControls & SC_GroupBoxCheckBox) {
        const quint32 mark = option->activeSubControls & SC_GroupBoxCheckBox ? state : state & ~Hover;
        const Box& indicator = look.box(Part::Indicator, mark);
        const QRect rect = proxy()->subControlRect(CC_GroupBox, option, SC_GroupBoxCheckBox, widget);
        drawBox(indicator, painter, rect);
        drawImage(indicator, painter, indicator.contents(rect));
    }
    if (group->subControls & SC_GroupBoxLabel && !group->text.isEmpty()) {
        const Box& title = look.box(Part::Title, state);
        painter->save();
        painter->setFont(box.font(painter->font()));
        // As Qt's own sheet does: in the middle of the room for the title and a space. The space has 3 px or 4 px.
        QRect room = proxy()->subControlRect(CC_GroupBox, option, SC_GroupBoxLabel, widget);
        room.setWidth(painter->fontMetrics().size(Qt::TextShowMnemonic, group->text + QLatin1Char(' ')).width());
        QProxyStyle::drawItemText(painter,
                                  room,
                                  Qt::TextShowMnemonic | Qt::AlignHCenter | Qt::AlignVCenter,
                                  painted(option->palette, title, { QPalette::WindowText }),
                                  option->state & State_Enabled,
                                  group->text,
                                  QPalette::WindowText);
        painter->restore();
    }
}

void
SheetStyle::drawComplexControl(ComplexControl control,
                               const QStyleOptionComplex* option,
                               QPainter* painter,
                               const QWidget* widget) const
{
    const Look* look = lookOf(widget);
    const Box* box = look != nullptr ? &look->box(Part::Widget, stateOf(option)) : nullptr;
    if (box != nullptr && box->any) {
        switch (control) {
            case CC_ToolButton:
                drawToolButton(*look, option, painter, widget);
                return;
            case CC_SpinBox:
                drawSpinBox(*look, option, painter);
                return;
            case CC_ComboBox: {
                drawBox(*box, painter, option->rect);
                const QRect area = proxy()->subControlRect(control, option, SC_ComboBoxArrow, widget);
                const Box& mark = look->box(Part::DownArrow, stateOf(option));
                drawImage(mark, painter, placed(mark, area, sizeOf(mark), Qt::AlignCenter, option->direction));
                return;
            }
            case CC_ScrollBar:
                drawScrollBar(*look, option, painter, widget);
                return;
            case CC_GroupBox:
                drawGroupBox(*look, option, painter, widget);
                return;
            default:
                break;
        }
    }
    QProxyStyle::drawComplexControl(control, option, painter, widget);
}

// ---- places and sizes -----------------------------------------------------------------------------------------------

std::optional<QRect>
SheetStyle::partRect(const Look& look,
                     ComplexControl control,
                     const QStyleOptionComplex* option,
                     SubControl subControl,
                     const QWidget* widget) const
{
    const quint32 state = stateOf(option);
    const Box& box = look.box(Part::Widget, state);
    const QRect all = option->rect;
    const QRect padded = box.paddingRect(all);
    const Qt::LayoutDirection direction = option->direction;
    switch (control) {
        case CC_SpinBox: {
            const auto* spin = qstyleoption_cast<const QStyleOptionSpinBox*>(option);
            const bool buttons = spin == nullptr || spin->buttonSymbols != QAbstractSpinBox::NoButtons;
            const int width = buttons ? sizeOf(look.box(Part::UpButton, state)).width() : 0;
            const QRect inside = box.contents(all);
            switch (subControl) {
                case SC_SpinBoxFrame:
                    return all;
                case SC_SpinBoxUp:
                    return visualRect(direction, all, QRect(padded.right() + 1 - width, padded.top(), width, padded.height() / 2));
                case SC_SpinBoxDown:
                    return visualRect(direction, all, QRect(padded.right() + 1 - width, padded.bottom() + 1 - padded.height() / 2,
                                                            width, padded.height() / 2));
                case SC_SpinBoxEditField: {
                    const int right = inside.right() - width;
                    return visualRect(direction, all, QRect(inside.topLeft(), QPoint(right, inside.bottom())));
                }
                default:
                    return std::nullopt;
            }
        }
        case CC_ComboBox: {
            const Box& drop = look.box(Part::DropDown, state);
            const QSize size(sizeOf(drop).width(), padded.height());
            const QRect button = placed(drop, padded, size, Qt::AlignRight | Qt::AlignTop, direction);
            switch (subControl) {
                case SC_ComboBoxFrame:
                case SC_ComboBoxListBoxPopup:
                    return all;
                case SC_ComboBoxArrow:
                    return button;
                case SC_ComboBoxEditField: {
                    const QRect inside = box.contents(all);
                    const int right = inside.right() - size.width();
                    return visualRect(direction, all, QRect(inside.topLeft(), QPoint(right, inside.bottom())));
                }
                default:
                    return std::nullopt;
            }
        }
        case CC_ScrollBar: {
            const auto* bar = qstyleoption_cast<const QStyleOptionSlider*>(option);
            if (bar == nullptr) {
                return std::nullopt;
            }
            const bool flat = bar->orientation == Qt::Horizontal;
            const QRect inside = box.contents(all);
            const int length = flat ? inside.width() : inside.height();
            const int least = leastHandle(look, flat);
            int size = length;
            if (bar->maximum != bar->minimum) {
                const qint64 range = static_cast<qint64>(bar->maximum) - bar->minimum;
                size = static_cast<int>(qint64{ bar->pageStep } * length / (range + bar->pageStep));
                size = std::min(std::max(size, least), length);
            }
            const int start = sliderPositionFromValue(bar->minimum, bar->maximum, bar->sliderPosition, length - size, bar->upsideDown);
            const auto along = [&](int from, int much) {
                const QRect rect = flat ? QRect(inside.left() + from, inside.top(), much, inside.height())
                                        : QRect(inside.left(), inside.top() + from, inside.width(), much);
                return visualRect(direction, all, rect);
            };
            switch (subControl) {
                case SC_ScrollBarSlider:
                    return along(start, size);
                case SC_ScrollBarGroove:
                    return inside;
                case SC_ScrollBarSubPage:
                    return along(0, start);
                case SC_ScrollBarAddPage:
                    return along(start + size, length - start - size);
                case SC_ScrollBarAddLine:
                case SC_ScrollBarSubLine:
                    return QRect();
                default:
                    return std::nullopt;
            }
        }
        case CC_GroupBox: {
            const auto* group = qstyleoption_cast<const QStyleOptionGroupBox*>(option);
            if (group == nullptr) {
                return std::nullopt;
            }
            const Box& title = look.box(Part::Title, state);
            const Box& indicator = look.box(Part::Indicator, state);
            const bool checkable = group->subControls & SC_GroupBoxCheckBox;
            const QFontMetrics metrics(box.font(widget != nullptr ? widget->font() : QApplication::font()));
            const QSize words(metrics.horizontalAdvance(group->text), metrics.height());
            const QSize mark = checkable ? sizeOf(indicator) : QSize(0, 0);
            const int gap = checkable ? 6 : 0; // [px]
            const QSize size = title.around(QSize(words.width() + mark.width() + gap, std::max(words.height(), mark.height())));
            const QRect area = title.inMargin ? all : padded;
            const QRect rect = placed(title, area, size, Qt::AlignTop | Qt::AlignLeft, direction);
            switch (subControl) {
                case SC_GroupBoxLabel:
                    return visualRect(direction, rect, title.contents(rect).adjusted(mark.width() + gap, checkable ? -1 : 0, 0, 0));
                case SC_GroupBoxCheckBox: {
                    const QRect inside = title.contents(rect);
                    return visualRect(direction, rect,
                                      QRect(QPoint(inside.left(), inside.top() - 1 + (inside.height() - mark.height()) / 2), mark));
                }
                case SC_GroupBoxFrame:
                    return box.borderRect(all);
                case SC_GroupBoxContents:
                    return box.contents(all);
                default:
                    return std::nullopt;
            }
        }
        default:
            return std::nullopt;
    }
}

QRect
SheetStyle::subControlRect(ComplexControl control,
                           const QStyleOptionComplex* option,
                           SubControl subControl,
                           const QWidget* widget) const
{
    if (const Look* look = lookOf(widget); look != nullptr && look->box(Part::Widget, stateOf(option)).any) {
        if (const auto rect = partRect(*look, control, option, subControl, widget)) {
            return *rect;
        }
    }
    return QProxyStyle::subControlRect(control, option, subControl, widget);
}

QStyle::SubControl
SheetStyle::hitTestComplexControl(ComplexControl control,
                                  const QStyleOptionComplex* option,
                                  const QPoint& position,
                                  const QWidget* widget) const
{
    if (control == CC_ScrollBar && lookOf(widget) != nullptr) {
        for (const SubControl part : { SC_ScrollBarSlider, SC_ScrollBarAddPage, SC_ScrollBarSubPage }) {
            if (proxy()->subControlRect(control, option, part, widget).contains(position)) {
                return part;
            }
        }
        return SC_None;
    }
    return QProxyStyle::hitTestComplexControl(control, option, position, widget);
}

QRect
SheetStyle::subElementRect(SubElement element, const QStyleOption* option, const QWidget* widget) const
{
    const Look* look = lookOf(widget);
    if (look == nullptr) {
        return QProxyStyle::subElementRect(element, option, widget);
    }
    const quint32 state = stateOf(option);
    const Box& box = look->box(Part::Widget, state);
    switch (element) {
        case SE_ShapedFrameContents:
            if (box.any && box.allSides) {
                return box.contents(option->rect);
            }
            if (box.any && (box.hasBorder || !box.frame().isNull())) { // a line on one side takes no room from the contents
                return option->rect.marginsRemoved(box.margin + box.padding);
            }
            break;
        case SE_LineEditContents:
        case SE_PushButtonContents:
        case SE_PushButtonFocusRect:
            return box.contents(option->rect);
        case SE_CheckBoxIndicator:
        case SE_RadioButtonIndicator: {
            const QRect inside = box.contents(option->rect);
            const QSize size = sizeOf(look->box(Part::Indicator, state));
            return alignedRect(option->direction, Qt::AlignLeft | Qt::AlignVCenter, size, inside);
        }
        case SE_CheckBoxContents:
        case SE_RadioButtonContents: {
            const QRect inside = box.contents(option->rect);
            const int start = sizeOf(look->box(Part::Indicator, state)).width() + std::max(box.spacing, 0);
            return visualRect(option->direction, inside, inside.adjusted(start, 0, 0, 0));
        }
        case SE_HeaderLabel:
            if (look->has(Part::Section)) {
                return look->box(Part::Section, state).contents(option->rect);
            }
            break;
        case SE_ItemViewItemCheckIndicator:
        case SE_ItemViewItemDecoration:
        case SE_ItemViewItemText:
            if (const auto* item = qstyleoption_cast<const QStyleOptionViewItem*>(option);
                item != nullptr && look->has(Part::Item)) {
                QStyleOptionViewItem inside = *item;
                inside.rect = look->box(Part::Item, state).contents(option->rect);
                return QProxyStyle::subElementRect(element, &inside, widget);
            }
            break;
        case SE_TabBarTabText:
        case SE_TabBarTabLeftButton:
        case SE_TabBarTabRightButton:
            if (const auto* tab = qstyleoption_cast<const QStyleOptionTab*>(option); tab != nullptr && look->has(Part::Tab)) {
                const Box& shape = look->box(Part::Tab, state);
                if (element == SE_TabBarTabText && tab->leftButtonSize.isEmpty() && tab->rightButtonSize.isEmpty() &&
                    tab->icon.isNull()) {
                    return shape.contents(option->rect);
                }
                if (element != SE_TabBarTabText) {
                    return QProxyStyle::subElementRect(element, option, widget);
                }
                QStyleOptionTab inside = *tab;
                inside.rect = shape.contents(option->rect);
                return QProxyStyle::subElementRect(element, &inside, widget);
            }
            break;
        case SE_TabWidgetTabPane:
        case SE_TabWidgetTabContents: {
            const auto* tabs = qstyleoption_cast<const QStyleOptionTabWidgetFrame*>(option);
            if (tabs == nullptr || !look->has(Part::Pane)) {
                break;
            }
            const Box& pane = look->box(Part::Pane, state);
            QRect rect = option->rect;
            const int high = tabs->tabBarSize.height() + pane.top.value_or(0);
            const int wide = tabs->tabBarSize.width() + pane.top.value_or(0);
            switch (tabs->shape) {
                case QTabBar::RoundedNorth:
                case QTabBar::TriangularNorth:
                    rect.setTop(rect.top() + high);
                    break;
                case QTabBar::RoundedSouth:
                case QTabBar::TriangularSouth:
                    rect.setBottom(rect.bottom() - high);
                    break;
                case QTabBar::RoundedWest:
                case QTabBar::TriangularWest:
                    rect.setLeft(rect.left() + wide);
                    break;
                case QTabBar::RoundedEast:
                case QTabBar::TriangularEast:
                    rect.setRight(rect.right() - wide);
                    break;
            }
            return element == SE_TabWidgetTabPane ? rect : pane.contents(rect);
        }
        case SE_ProgressBarGroove:
        case SE_ProgressBarContents:
        case SE_ProgressBarLabel:
            return box.contents(option->rect);
        default:
            break;
    }
    return QProxyStyle::subElementRect(element, option, widget);
}

QSize
SheetStyle::sizeFromContents(ContentsType type, const QStyleOption* option, const QSize& size, const QWidget* widget) const
{
    const Look* look = lookOf(widget);
    if (look == nullptr || option == nullptr) {
        if (type == CT_LineEdit && m_looks && widget != nullptr &&
            qobject_cast<const QAbstractSpinBox*>(widget->parentWidget()) != nullptr) {
            return size; // its owner draws the frame around it
        }
        return QProxyStyle::sizeFromContents(type, option, size, widget);
    }
    const quint32 state = stateOf(option);
    const Box& box = look->box(Part::Widget, state);
    switch (type) {
        case CT_PushButton:
        case CT_LineEdit:
            if (box.any) {
                return box.around(size);
            }
            break;
        case CT_ToolButton:
            if (box.any) {
                const auto* button = qstyleoption_cast<const QStyleOptionToolButton*>(option);
                const bool split = button != nullptr && button->features & QStyleOptionToolButton::MenuButtonPopup;
                // The menu's arrow lies in the padding. 3 px: as Qt adds to a tool button that a sheet draws.
                const int arrow = split ? proxy()->pixelMetric(PM_MenuButtonIndicator, option, widget) : 0;
                return box.around(size - QSize(arrow, 0)) + QSize(3, 3);
            }
            break;
        case CT_ComboBox:
            if (box.any) {
                return box.around(size + QSize(sizeOf(look->box(Part::DropDown, state)).width() + 2, 0));
            }
            break;
        case CT_SpinBox:
            if (const auto* spin = qstyleoption_cast<const QStyleOptionSpinBox*>(option); spin != nullptr && box.any) {
                const bool buttons = spin->buttonSymbols != QAbstractSpinBox::NoButtons;
                const int width = buttons ? sizeOf(look->box(Part::UpButton, state)).width() + kSpinButton : 0;
                return box.around(size + QSize(width + 2 * kSpinFrame, kSpinFrame));
            }
            break;
        case CT_ProgressBar:
            if (box.any) {
                return box.around(size);
            }
            break;
        case CT_CheckBox:
        case CT_RadioButton: {
            const QSize mark = sizeOf(look->box(Part::Indicator, state));
            const int gap = std::max(box.spacing, 0);
            return box.around(QSize(size.width() + mark.width() + gap, std::max(size.height(), mark.height())));
        }
        case CT_HeaderSection:
            if (const auto* header = qstyleoption_cast<const QStyleOptionHeader*>(option);
                header != nullptr && look->has(Part::Section)) {
                const Box& section = look->box(Part::Section, state);
                const QSize words = header->fontMetrics.size(0, header->text);
                QSize inside = words + QSize(4, 4); // [px] Fusion's margin around a header's words
                if (!header->icon.isNull()) {
                    const int icon = proxy()->pixelMetric(PM_SmallIconSize, option, widget);
                    inside = QSize(words.width() + icon + 4, std::max(words.height(), icon));
                }
                if (header->sortIndicator != QStyleOptionHeader::None) {
                    inside.rwidth() += inside.height() + 2;
                }
                return section.around(inside);
            }
            break;
        case CT_ItemViewItem:
            if (look->has(Part::Item)) {
                return look->box(Part::Item, state).around(QProxyStyle::sizeFromContents(type, option, size, widget));
            }
            break;
        case CT_TabBarTab:
            if (const auto* tab = qstyleoption_cast<const QStyleOptionTab*>(option); tab != nullptr && look->has(Part::Tab)) {
                const Box& shape = look->box(Part::Tab, state);
                const QFont plain = widget->font(); // `size` was measured with it, and the tab's own is bolder
                const auto wide = [&](const QFont& font) {
                    return QFontMetrics(font).size(Qt::TextShowMnemonic, tab->text).width();
                };
                return shape.around(size + QSize(wide(shape.font(plain)) - wide(plain), 0));
            }
            break;
        case CT_MenuBar:
        case CT_Menu:
            return size;
        case CT_MenuBarItem:
            if (look->has(Part::Item)) {
                return look->box(Part::Item, state).around(size);
            }
            break;
        case CT_MenuItem:
            if (const auto* item = qstyleoption_cast<const QStyleOptionMenuItem*>(option);
                item != nullptr && look->has(Part::Item)) {
                if (item->menuItemType == QStyleOptionMenuItem::Separator) {
                    return QSize(size.width(), sizeOf(look->box(Part::Separator, state)).height());
                }
                const int iconSide = proxy()->pixelMetric(PM_SmallIconSize, option, widget);
                const bool marked = item->maxIconWidth > 0 || item->menuHasCheckableItems;
                const int column = marked ? std::max(item->maxIconWidth, iconSide) + kMenuGap : 0;
                const int between = item->text.contains('\t') ? 2 * kMenuGap : 0;
                const int width = QProxyStyle::sizeFromContents(type, option, size, widget).width();
                return look->box(Part::Item, state)
                  .around(QSize(std::max(width, size.width() + column + between), size.height()));
            }
            break;
        case CT_GroupBox:
            return size.grownBy(box.frame());
        default:
            break;
    }
    return QProxyStyle::sizeFromContents(type, option, size, widget);
}

int
SheetStyle::pixelMetric(PixelMetric metric, const QStyleOption* option, const QWidget* widget) const
{
    const Look* look = lookOf(widget);
    if (look == nullptr) {
        return QProxyStyle::pixelMetric(metric, option, widget);
    }
    const quint32 state = option != nullptr ? stateOf(option) : 0U;
    const Box& box = look->box(Part::Widget, state);
    switch (metric) {
        case PM_MessageBoxIconSize:
            if (box.iconSize > 0) {
                return box.iconSize;
            }
            break;
        case PM_MenuButtonIndicator: // a tool button's lies in its padding
            if (look->has(Part::MenuIndicator) && qobject_cast<const QPushButton*>(widget) != nullptr) {
                return sizeOf(look->box(Part::MenuIndicator, state)).width();
            }
            break;
        case PM_ButtonMargin:
        case PM_ButtonDefaultIndicator:
        case PM_ButtonShiftHorizontal:
        case PM_ButtonShiftVertical:
            if (box.any) {
                return 0;
            }
            break;
        case PM_DefaultFrameWidth:
            if (box.hasBorder) {
                return box.border[0].width + box.padding.left();
            }
            break;
        case PM_SpinBoxFrameWidth:
        case PM_ComboBoxFrameWidth:
            if (box.any) {
                return box.border[0].width;
            }
            break;
        case PM_ToolTipLabelFrameWidth:
            if (box.any) {
                return box.frame().left();
            }
            break;
        case PM_IndicatorWidth:
        case PM_ExclusiveIndicatorWidth:
            if (look->has(Part::Indicator)) {
                return sizeOf(look->box(Part::Indicator, state)).width();
            }
            break;
        case PM_IndicatorHeight:
        case PM_ExclusiveIndicatorHeight:
            if (look->has(Part::Indicator)) {
                return sizeOf(look->box(Part::Indicator, state)).height();
            }
            break;
        case PM_CheckBoxLabelSpacing:
        case PM_RadioButtonLabelSpacing:
        case PM_ToolBarItemSpacing:
            if (box.spacing >= 0) {
                return box.spacing;
            }
            break;
        case PM_ToolBarFrameWidth:
            if (box.any) {
                return 0;
            }
            break;
        case PM_ToolBarItemMargin:
            if (box.any) {
                return box.padding.left();
            }
            break;
        case PM_ToolBarSeparatorExtent:
            if (look->has(Part::Separator)) {
                return sizeOf(look->box(Part::Separator, state)).width();
            }
            break;
        case PM_ScrollBarExtent:
            if (const auto* bar = qobject_cast<const QScrollBar*>(widget)) {
                return bar->orientation() == Qt::Horizontal ? look->box(Part::Widget, Horizontal).size.height()
                                                            : look->box(Part::Widget, Vertical).size.width();
            }
            break;
        case PM_DockWidgetTitleMargin:
            if (look->has(Part::Title)) {
                const QMargins frame = look->box(Part::Title, state).frame();
                return frame.bottom() - 1;
            }
            break;
        case PM_ScrollBarSliderMin:
            if (const auto* bar = qobject_cast<const QScrollBar*>(widget)) {
                return leastHandle(*look, bar->orientation() == Qt::Horizontal);
            }
            break;
        case PM_ScrollView_ScrollBarSpacing:
        case PM_ScrollView_ScrollBarOverlap:
            return 0;
        case PM_SplitterWidth:
            if (look->has(Part::Handle)) {
                const auto* splitter = qobject_cast<const QSplitter*>(widget);
                const bool flat = splitter != nullptr && splitter->orientation() == Qt::Horizontal;
                const Box& handle = look->box(Part::Handle, flat ? Horizontal : Vertical);
                return flat ? handle.size.width() : handle.size.height();
            }
            break;
        case PM_TabBarTabHSpace:
        case PM_TabBarTabVSpace:
        case PM_TabBarTabOverlap:
        case PM_TabBarBaseOverlap:
        case PM_TabBarTabShiftVertical:
        case PM_TabBarTabShiftHorizontal:
        case PM_TabBarBaseHeight:
            if (look->has(Part::Tab) || look->has(Part::Pane)) {
                return 0;
            }
            break;
        case PM_MenuHMargin:
        case PM_MenuVMargin:
            if (box.any) {
                return box.padding.left();
            }
            break;
        case PM_MenuPanelWidth:
        case PM_MenuBarPanelWidth:
            if (box.any) {
                return box.border[0].width;
            }
            break;
        case PM_MenuBarHMargin:
        case PM_MenuBarVMargin:
            if (box.any) {
                return 0;
            }
            break;
        default:
            break;
    }
    return QProxyStyle::pixelMetric(metric, option, widget);
}

int
SheetStyle::styleHint(StyleHint hint, const QStyleOption* option, const QWidget* widget, QStyleHintReturn* returned) const
{
    if (const Look* look = lookOf(widget)) {
        const Box& box = look->box(Part::Widget, option != nullptr ? stateOf(option) : 0U);
        if (hint == SH_ComboBox_Popup && box.popup >= 0) {
            return box.popup;
        }
        if (hint == SH_Table_GridLineColor && box.grid) {
            return static_cast<int>(box.grid->rgba());
        }
    }
    return QProxyStyle::styleHint(hint, option, widget, returned);
}

} // namespace sms
