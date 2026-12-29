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
#include "scene_widget.h"

#include <QJsonArray>
#include <QJsonObject>
#include <QPainter>
#include <QTimer>

namespace sms {

namespace {

constexpr int kSmoothEdges = 4;     // samples per pixel in full quality
constexpr std::size_t kWatched = 5; // frames timed before the quality is reduced
constexpr int kAskAgainMs = 500;    // after a lost context

} // namespace

SceneWidget::SceneWidget(bool processorReduced, QWidget* parent) : QWidget(parent)
{
    setAttribute(Qt::WA_OpaquePaintEvent);
    std::unique_ptr<GlContext> context = GlContext::make(&why_);
    if (context != nullptr && context->take()) {
        software_ = context->software();
        last_.renderer = context->renderer;
        context->release();
        reduced_ = autoReduced_ = processorReduced && software_;
        thread_ = std::make_unique<SceneThread>(std::move(context), this, [this](const Drawn& picture) { drawn(picture); },
                                                [this] { change(); });
    }
}

SceneWidget::~SceneWidget() = default;

void
SceneWidget::setReduced(bool on)
{
    if (reduced_ != on) {
        reduced_ = on;
        timeAgain();
        change();
    }
}

void
SceneWidget::configure(bool automatic, double reduceAboveMs)
{
    automatic_ = automatic;
    if (reduceAboveMs > 0.0) {
        reduceAboveMs_ = reduceAboveMs;
    }
}

/// The next picture is asked for when Qt has handled what else has come, and not before the last one is there.
void
SceneWidget::change()
{
    changed_ = true;
    if (!planned_ && !waiting_) {
        planned_ = true;
        QTimer::singleShot(0, this, [this] {
            planned_ = false;
            ask();
        });
    }
}

void
SceneWidget::ask()
{
    if (!changed_ || waiting_ || !ready() || !isVisible()) {
        return;
    }
    changed_ = false;
    Scene scene = build();
    if (thread_ == nullptr) { // what is painted over the picture still follows
        arrived(scene.number);
        update();
        return;
    }
    waiting_ = true;
    thread_->post(std::move(scene));
}

void
SceneWidget::drawn(const Drawn& picture)
{
    last_ = picture;
    waiting_ = false;
    if (picture.picture.isNull()) { // the driver starts again: ask until it answers
        QTimer::singleShot(kAskAgainMs, this, [this] { change(); });
    } else {
        picture_ = picture.picture;
        watch(picture.tookMs);
    }
    arrived(picture.number);
    update();
    if (changed_) {
        change();
    }
}

/// Reduced quality when the median of the first frames takes longer than wanted.
void
SceneWidget::watch(double tookMs)
{
    if (reduced_ || !automatic_ || times_.size() >= kWatched) {
        return;
    }
    times_.push_back(tookMs);
    if (times_.size() < kWatched) {
        change();
        return;
    }
    std::vector<double> sorted = times_;
    std::sort(sorted.begin(), sorted.end());
    if (sorted[kWatched / 2] > reduceAboveMs_) {
        reduced_ = autoReduced_ = true;
        change();
        if (onReduced) {
            onReduced(false);
        }
    }
}

QImage
SceneWidget::drawNow()
{
    if (thread_ == nullptr || !ready()) {
        return {};
    }
    Scene scene = build();
    const std::uint64_t number = scene.number;
    const QImage picture = thread_->drawNow(std::move(scene));
    waiting_ = false;
    if (!picture.isNull()) {
        picture_ = picture;
        arrived(number);
    }
    change();
    update();
    return picture;
}

QSize
SceneWidget::pixels(QSizeF size) const
{
    return {std::max(1, qRound(size.width() * ratio())), std::max(1, qRound(size.height() * ratio()))};
}

int
SceneWidget::samples() const
{
    return reduced_ ? 0 : kSmoothEdges;
}

void
SceneWidget::paintPicture(QPainter& painter, const QRectF& box, const QColor& ink) const
{
    if (!picture_.isNull()) {
        painter.setRenderHint(QPainter::SmoothPixmapTransform, picture_.size() != box.size().toSize());
        painter.drawImage(box, picture_);
    }
    if (thread_ == nullptr) {
        painter.setPen(ink);
        painter.drawText(box.adjusted(40, 40, -40, -40), Qt::AlignCenter | Qt::TextWordWrap, why_);
    }
}

QJsonObject
SceneWidget::quality() const
{
    return {{QStringLiteral("quality"), reduced_ ? QStringLiteral("reduced") : QStringLiteral("full")},
            {QStringLiteral("autoQuality"), automatic_},
            {QStringLiteral("autoReduced"), autoReduced_},
            {QStringLiteral("software"), software_},
            {QStringLiteral("rendererName"), last_.renderer},
            {QStringLiteral("fault"), last_.fault},
            {QStringLiteral("why"), why_},
            {QStringLiteral("picture"), picture_.isNull() ? QJsonValue() : QJsonArray{picture_.width(), picture_.height()}},
            {QStringLiteral("drawnMs"), last_.tookMs},
            {QStringLiteral("drawn"), static_cast<qint64>(last_.number)},
            {QStringLiteral("waiting"), waiting()}};
}

// ------------------------------------------------------------------------------------------------ Qt's events

void
SceneWidget::resizeEvent(QResizeEvent*)
{
    change();
}

void
SceneWidget::showEvent(QShowEvent*)
{
    change();
}

} // namespace sms
