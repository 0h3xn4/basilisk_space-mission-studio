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

#include "sms_view3d.h"

#include "mission_view.h"
#include "model_view.h"

#include <QBuffer>
#include <QJsonArray>
#include <QJsonDocument>


namespace {

using Do = std::function<void(sms::MissionView&, const QJsonArray&)>;

/// By the names the web page has for them (gui/assets/mission_view/mission_view.js).
const QHash<QString, Do>&
actions()
{
    using sms::MissionView;
    static const QHash<QString, Do> all{
      {QStringLiteral("load"),
       [](MissionView& view, const QJsonArray& with) {
           view.load(sms::MissionData::read(with[0].toObject()), with[1][u"keepCamera"].toBool());
       }},
      {QStringLiteral("append"),
       [](MissionView& view, const QJsonArray& with) {
           view.append(with[0].toObject(), with[1].toBool());
       }},
      {QStringLiteral("setStyle"),
       [](MissionView& view, const QJsonArray& with) { view.setStyle(with[0].toObject()); }},
      {QStringLiteral("setFrame"),
       [](MissionView& view, const QJsonArray& with) { view.setFrame(with[0].toInt()); }},
      {QStringLiteral("setView"),
       [](MissionView& view, const QJsonArray& with) {
           view.setView(sms::ViewChoice::read(with[0].toObject()));
       }},
      {QStringLiteral("resetView"), [](MissionView& view, const QJsonArray&) { view.resetView(); }},
      {QStringLiteral("setCamera"),
       [](MissionView& view, const QJsonArray& with) { view.setCamera(sms::readVector(with[0])); }},
      {QStringLiteral("setToggle"),
       [](MissionView& view, const QJsonArray& with) {
           view.setToggle(with[0].toString(), with[1].toBool());
       }},
      {QStringLiteral("setQuality"),
       [](MissionView& view, const QJsonArray& with) { view.setReduced(with[0].toString() == u"reduced"); }},
      {QStringLiteral("configure"),
       [](MissionView& view, const QJsonArray& with) {
           view.configure(with[0][u"auto_quality"].toBool(true), with[0][u"reduce_above_ms"].toDouble());
       }},
      {QStringLiteral("setPlayback"),
       [](MissionView& view, const QJsonArray& with) {
           view.setPlayback(with[0][u"speed"].toString(), with[0][u"playing"].toBool());
       }},
      {QStringLiteral("setLive"),
       [](MissionView& view, const QJsonArray& with) { view.setLive(with[0].toBool()); }},
      {QStringLiteral("setValues"),
       [](MissionView& view, const QJsonArray& with) {
           view.setValues(with[0][u"craft"].toInt(), with[0][u"reference"].toString());
       }},
      {QStringLiteral("setTemperatures"),
       [](MissionView& view, const QJsonArray& with) {
           view.setTemperatures(with[0].toObject());
       }},
      {QStringLiteral("setTargets"),
       [](MissionView& view, const QJsonArray& with) { view.setTargets(with[0].toObject()); }},
    };
    return all;
}

sms::MissionView*
viewOf(void* view)
{
    return dynamic_cast<sms::MissionView*>(static_cast<QWidget*>(view));
}

sms::ModelView*
modelOf(void* view)
{
    return dynamic_cast<sms::ModelView*>(static_cast<QWidget*>(view));
}

using Take = void (*)(const char* bytes, int64_t size);

void
giveState(const QJsonObject& state, Take take)
{
    const QByteArray text = QJsonDocument(state).toJson(QJsonDocument::Compact);
    take(text.constData(), text.size());
}

void
givePicture(const QImage& picture, Take take)
{
    QByteArray bytes;
    QBuffer buffer(&bytes);
    buffer.open(QIODevice::WriteOnly);
    if (!picture.isNull()) {
        picture.save(&buffer, "PNG");
    }
    take(bytes.constData(), bytes.size());
}

} // namespace

int
sms_view3d_abi(void)
{
    return 5;
}

const char*
sms_view3d_qt(void)
{
    return QT_VERSION_STR;
}

void*
sms_mission_view_new(void* parent, const char* pictures_utf8, void (*reduced)(int software),
                     void (*details)(const char* name_utf8, int on))
{
    auto* view = new sms::MissionView(QString::fromUtf8(pictures_utf8), static_cast<QWidget*>(parent));
    if (reduced != nullptr) {
        view->onReduced = [reduced](bool software) { reduced(software ? 1 : 0); };
    }
    if (details != nullptr) {
        view->onDetails = [details](const QString& name, bool on) { details(name.toUtf8().constData(), on ? 1 : 0); };
    }
    return static_cast<QWidget*>(view);
}

int
sms_mission_view_do(void* view, const char* what_utf8, const char* json_utf8)
{
    auto* shown = viewOf(view);
    const QJsonDocument with = QJsonDocument::fromJson(json_utf8);
    if (shown == nullptr || !with.isArray()) {
        return 1;
    }
    const auto found = actions().constFind(QString::fromUtf8(what_utf8));
    if (found == actions().constEnd()) {
        return 2;
    }
    (*found)(*shown, with.array());
    return 0;
}

void
sms_mission_view_state(void* view, void (*take)(const char* bytes, int64_t size))
{
    if (const auto* shown = viewOf(view)) {
        giveState(shown->state(), take);
    }
}

void
sms_mission_view_picture(void* view, int frame, void (*take)(const char* bytes, int64_t size))
{
    if (auto* shown = viewOf(view)) {
        givePicture(shown->snapshot(frame), take);
    }
}

void*
sms_model_view_new(void* parent, void (*done)(int what, const char* json_utf8))
{
    auto* view = new sms::ModelView(static_cast<QWidget*>(parent));
    if (done != nullptr) {
        view->onDone = [done](char what, const QJsonValue& with) {
            done(what, QJsonDocument(QJsonArray{with}).toJson(QJsonDocument::Compact).constData());
        };
    }
    return static_cast<QWidget*>(view);
}

int
sms_model_view_set(void* view, const char* json_utf8, const double* values, const int64_t* starts, int64_t arrays)
{
    auto* shown = modelOf(view);
    const QJsonDocument spec = QJsonDocument::fromJson(json_utf8);
    if (shown == nullptr || !spec.isObject() || arrays < 0) {
        return 1;
    }
    std::vector<std::span<const double>> given;
    for (int64_t k = 0; k < arrays; ++k) {
        given.emplace_back(values + starts[k], static_cast<std::size_t>(starts[k + 1] - starts[k]));
    }
    shown->setFigure(spec.object(), given);
    return 0;
}

void
sms_model_view_state(void* view, void (*take)(const char* bytes, int64_t size))
{
    if (const auto* shown = modelOf(view)) {
        giveState(shown->state(), take);
    }
}

void
sms_model_view_picture(void* view, void (*take)(const char* bytes, int64_t size))
{
    if (auto* shown = modelOf(view)) {
        givePicture(shown->snapshot(), take);
    }
}
