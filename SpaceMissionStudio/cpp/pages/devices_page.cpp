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

#include "device_list.h"
#include "form.h"
#include "pages.h"

#include <QLabel>

using namespace Qt::Literals::StringLiterals;

namespace sms {

void
devicesPage(Form& form, const PageContext& context)
{
    const auto list = [&form, &context](const char* path, const QString& title) {
        form.note(title)->setProperty("role", u"heading"_s);
        form.edit(path, {}, new DeviceList(context.offers[u"devices"][path].toArray()));
    };
    list("sensors", "Sensors");
    list("actuators", "Actuators");
    form.finish();
}

} // namespace sms
