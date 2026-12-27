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
#include "sms_style.h"

int
sms_style_abi(void)
{
    return 1;
}

const char*
sms_style_qt(void)
{
    return QT_VERSION_STR;
}

void*
sms_style_new(sms_style_polished polished)
{
    auto* style = new sms::SheetStyle;
    if (polished != nullptr) {
        style->onPolished = [polished](char kind, QWidget* widget) { polished(kind, widget); };
    }
    return static_cast<QProxyStyle*>(style);
}

const char*
sms_style_sheet(void* style, const char* sheet)
{
    static QByteArray problems;
    if (auto* mine = qobject_cast<sms::SheetStyle*>(static_cast<QProxyStyle*>(style))) {
        mine->setSheet(QString::fromUtf8(sheet));
        problems = mine->problems().join('\n').toUtf8();
    }
    return problems.constData();
}

void
sms_style_icon(void* style, int standard_pixmap, const void* icon)
{
    if (auto* mine = qobject_cast<sms::SheetStyle*>(static_cast<QProxyStyle*>(style))) {
        mine->setIcon(static_cast<QStyle::StandardPixmap>(standard_pixmap), *static_cast<const QIcon*>(icon));
    }
}
