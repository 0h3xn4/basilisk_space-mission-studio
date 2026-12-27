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
// The parameters of a sensor, an actuator, a flight software mode or a control law: rows that the app describes.

#include "pages.h"

#include "form.h"

#include <QJsonArray>
#include <QJsonObject>

namespace sms {

void
paramsPage(Form& form, const PageContext& context)
{
    const QJsonArray params = context.offers[u"params"].toArray();
    const QStringList kinds{ "number", "yes", "text", "vector" };
    form.wideGaps();
    if (params.isEmpty()) {
        form.hint(context.offers[u"emptyText"].toString());
        return;
    }
    const bool headings = context.offers[u"headings"].toBool() && params[0][u"required"].toBool();
    for (qsizetype k = 0; k < params.size(); ++k) { // the required ones come first
        const QJsonObject one = params[k].toObject();
        Param param{ .key = one[u"key"].toString(),
                     .text = one[u"text"].toString(),
                     .unit = one[u"unit"].toString(),
                     .tip = one[u"tip"].toString(),
                     .kind = static_cast<Param::Kind>(kinds.indexOf(one[u"kind"].toString())),
                     .required = one[u"required"].toBool(),
                     .whole = one[u"whole"].toBool(),
                     .scale = one[u"scale"].toDouble(1.0),
                     .choices = {},
                     .editable = one[u"editable"].toBool(),
                     .normalizable = one[u"normalizable"].toBool(),
                     .example = one[u"example"] };
        for (const QJsonValue& choice : one[u"choices"].toArray())
            param.choices << choice.toString();
        if (headings && (k == 0 || param.required != params[k - 1][u"required"].toBool()))
            form.heading(param.required ? "Required" : "Optional");
        form.param(param);
    }
}

} // namespace sms
