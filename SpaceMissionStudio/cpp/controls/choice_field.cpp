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
#include "choice_field.h"

#include "measures.h"

#include <QStyleOptionComboBox>
#include <QStylePainter>

namespace sms {

ChoiceField::ChoiceField(QWidget* parent)
  : QComboBox(parent)
{
    setMaximumWidth(kChoiceWidth);
}

// Room beside the text, so an entry that the field was sized for is shown whole.
QSize
ChoiceField::sizeHint() const
{
    return QComboBox::sizeHint() + QSize(kSpaceMedium, 0);
}

void
ChoiceField::paintEvent(QPaintEvent*)
{
    QStylePainter painter(this);
    painter.setPen(palette().color(QPalette::Text));
    QStyleOptionComboBox option;
    initStyleOption(&option);
    painter.drawComplexControl(QStyle::CC_ComboBox, option);
    if (currentIndex() < 0 && !placeholderText().isEmpty()) {
        option.palette.setBrush(QPalette::ButtonText, option.palette.placeholderText());
        option.currentText = placeholderText();
    }
    const QRect field = style()->subControlRect(QStyle::CC_ComboBox, &option, QStyle::SC_ComboBoxEditField, this);
    const int room = field.width() - (option.currentIcon.isNull() ? 0 : option.iconSize.width()) - kSpaceMedium;
    option.currentText = fontMetrics().elidedText(option.currentText, Qt::ElideRight, std::max(room, 0));
    painter.drawControl(QStyle::CE_ComboBoxLabel, option);
}

} // namespace sms
