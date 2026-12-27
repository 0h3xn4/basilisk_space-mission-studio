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
#include "model_view.h"

#include <QApplication>
#include <QJsonArray>
#include <QMouseEvent>
#include <QPainter>

namespace sms {

namespace {

constexpr double kWheelStep = 120.0;    // Qt's angle of one step of a mouse wheel
const Vec3 kLight{ -0.35, 0.55, 0.76 }; // over the camera's left shoulder, in its axes

QJsonObject
said(const Camera& camera)
{
    const auto point = [](const Vec3& v) {
        return QJsonObject{ { QStringLiteral("x"), v.x }, { QStringLiteral("y"), v.y }, { QStringLiteral("z"), v.z } };
    };
    return { { QStringLiteral("eye"), point(camera.position) },
             { QStringLiteral("up"), point(camera.up) },
             { QStringLiteral("center"), point(camera.target) } };
}

} // namespace

ModelView::ModelView(QWidget* parent)
    : SceneWidget(false, parent)
{
    setMouseTracking(true);
    setFocusPolicy(Qt::StrongFocus); // the keys of the bar over it work while it has the focus
}

void
ModelView::setFigure(const QJsonObject& spec, const std::vector<std::span<const double>>& arrays)
{
    const auto before = std::move(figure_);
    figure_ = std::make_shared<ModelFigure>(spec, arrays, before ? before->lastShape() : 0);
    if (before) {
        for (int shape = before->firstShape(); shape <= before->lastShape(); ++shape) {
            dropped_.push_back(shape);
        }
    }
    if (!before || before->revision() != figure_->revision()) {
        camera_ = figure_->camera();
    } else {
        figure_->hideAs(*before);
    }
    camera_.parallel = figure_->camera().parallel;
    pointed_.reset(); // of a trace that may be gone
    timeAgain();
    change();
}

QSizeF
ModelView::room() const
{
    return { static_cast<double>(width()),
             std::max(1.0, height() - (figure_ ? figure_->top() + figure_->bottom() : 0.0)) };
}

std::optional<std::size_t>
ModelView::entry(QPointF at) const
{
    return figure_ && at.y() < figure_->top() ? figure_->legendAt(at, width(), font()) : std::nullopt;
}

Scene
ModelView::build()
{
    Scene scene;
    scene.changes = figure_->changes();
    scene.dropped = std::exchange(dropped_, {});
    scene.items = figure_->items(camera_, ratio());
    scene.camera = camera_;
    scene.light = camera_.axes() * unit(kLight);
    scene.background = figure_->background();
    scene.pixels = pixels(room());
    scene.samples = samples();
    scene.number = ++number_;
    asked_.push_back({ scene.number, figure_, camera_ });
    return scene;
}

void
ModelView::arrived(std::uint64_t number)
{
    while (!asked_.empty() && asked_.front().number < number) {
        asked_.pop_front();
    }
    if (!asked_.empty() && asked_.front().number == number) {
        shown_ = std::move(asked_.front());
        asked_.pop_front();
    }
}

void
ModelView::paint(QPainter& painter) const
{
    painter.fillRect(rect(), figure_ ? figure_->background() : palette().color(QPalette::Window));
    if (!figure_) {
        return;
    }
    painter.save();
    painter.translate(corner());
    paintPicture(painter, QRectF(QPointF(), room()), figure_->ink());
    painter.setRenderHint(QPainter::Antialiasing);
    if (shown_.figure) {
        shown_.figure->paintWords(painter, room(), shown_.camera);
    }
    painter.restore();
    painter.setRenderHint(QPainter::Antialiasing);
    figure_->paintHead(painter, width());
}

QImage
ModelView::snapshot()
{
    if (drawNow().isNull()) {
        return {};
    }
    QImage picture(size() * devicePixelRatioF(), QImage::Format_RGB32);
    picture.setDevicePixelRatio(devicePixelRatioF());
    QPainter painter(&picture);
    painter.setFont(font());
    paint(painter);
    return picture;
}

QJsonObject
ModelView::state() const
{
    QJsonObject all = quality();
    const QJsonObject figure = figure_ ? figure_->state() : QJsonObject();
    for (auto it = figure.begin(); it != figure.end(); ++it) {
        all[it.key()] = it.value();
    }
    all[u"camera"] = said(camera_);
    all[u"parallel"] = camera_.parallel;
    all[u"room"] = QJsonArray{ room().width(), room().height() };
    all[u"pointed"] = pointed_ ? figure_->traces()[pointed_->trace].name : QString();
    all[u"hover"] = pointed_ ? figure_->hoverText(*pointed_) : QString();
    return all;
}

// ------------------------------------------------------------------------------------------------ Qt's events

void
ModelView::paintEvent(QPaintEvent*)
{
    QPainter painter(this);
    paint(painter);
    if (pointed_ && held_ == Qt::NoButton) {
        painter.translate(corner());
        figure_->paintHover(painter, room(), pointer_ - corner(), figure_->hoverText(*pointed_));
    }
}

/// The pointer is at `at` with no button held.
void
ModelView::point(QPointF at)
{
    pointer_ = at;
    const bool had = pointed_.has_value();
    const QPointF inside = at - corner();
    pointed_ = figure_ && canDraw() && QRectF(QPointF(), room()).contains(inside) ? figure_->at(inside, room(), camera_)
                                                                                  : std::nullopt;
    if (pointed_) {
        const ModelTrace& trace = figure_->traces()[pointed_->trace];
        const bool picks = !trace.part.isEmpty() || !trace.works.isEmpty() || trace.elements;
        setCursor(picks ? Qt::PointingHandCursor : Qt::ArrowCursor);
    } else if (entry(at)) {
        setCursor(Qt::PointingHandCursor);
    } else {
        unsetCursor();
    }
    if (had || pointed_) {
        update();
    }
}

void
ModelView::click(QPointF at)
{
    if (const std::optional<std::size_t> trace = entry(at)) {
        figure_->toggle(*trace);
        change();
        return;
    }
    point(at);
    if (!pointed_ || !onDone) {
        return;
    }
    // A copy: what is done may show another figure.
    const std::size_t point = pointed_->point;
    const ModelTrace& trace = figure_->traces()[pointed_->trace];
    const QString part = trace.part;
    const auto last = trace.works.size() - 1;
    const QString work = last < 0 ? QString() : trace.works[std::min(static_cast<qsizetype>(point), last)];
    if (trace.elements) {
        onDone('e', static_cast<qint64>(point));
    } else if (!part.isEmpty()) {
        onDone('p', part);
    } else if (!work.isEmpty()) {
        onDone('w', work);
    }
}

void
ModelView::cameraMoved()
{
    change();
    if (onDone) {
        onDone('c', said(camera_));
    }
}

void
ModelView::mousePressEvent(QMouseEvent* event)
{
    pointer_ = pressed_ = event->position();
    held_ = event->button();
    dragged_ = false;
    update();
}

void
ModelView::mouseMoveEvent(QMouseEvent* event)
{
    if (held_ == Qt::NoButton) {
        point(event->position());
        return;
    }
    if (!dragged_ && (event->position() - pressed_).manhattanLength() < QApplication::startDragDistance()) {
        return;
    }
    dragged_ = true;
    const QPointF way = event->position() - pointer_;
    pointer_ = event->position();
    const bool shifted = (event->modifiers() & (Qt::ControlModifier | Qt::ShiftModifier | Qt::MetaModifier)) != 0;
    if (held_ == Qt::RightButton || (held_ == Qt::LeftButton && shifted)) {
        camera_.move(way.x(), way.y(), room().height());
    } else if (held_ == Qt::LeftButton) {
        camera_.turn(way.x(), way.y(), room().height());
    } else {
        camera_.zoom(-way.y() / 20.0);
    }
    change();
}

void
ModelView::mouseReleaseEvent(QMouseEvent* event)
{
    const Qt::MouseButton held = std::exchange(held_, Qt::NoButton);
    if (std::exchange(dragged_, false)) {
        cameraMoved();
        point(event->position());
    } else if (held == Qt::LeftButton) {
        click(event->position());
    }
}

void
ModelView::mouseDoubleClickEvent(QMouseEvent* event)
{
    if (figure_ && !entry(event->position())) {
        camera_ = figure_->camera();
        cameraMoved();
    }
}

void
ModelView::wheelEvent(QWheelEvent* event)
{
    const double angle = event->angleDelta().y() != 0 ? event->angleDelta().y() : event->angleDelta().x();
    camera_.zoom(angle / kWheelStep);
    cameraMoved();
    point(event->position());
    event->accept();
}

void
ModelView::leaveEvent(QEvent*)
{
    pointed_.reset();
    update();
}

} // namespace sms
