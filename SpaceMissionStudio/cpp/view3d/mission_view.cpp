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

#include "mission_view.h"

#include <QDateTime>
#include <QJsonArray>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QTimeZone>

namespace sms {

namespace {

constexpr double kWheelStep = 120.0;  // Qt's angle of one step of a mouse wheel
constexpr double kGlyphBox = 14.0;    // the box the station's sign is drawn in

/// A station's sign: a triangle on a mast, on a foot.
QPainterPath
stationSign()
{
    QPainterPath sign;
    sign.addPolygon(QPolygonF({{7.0, 1.0}, {12.5, 8.5}, {1.5, 8.5}, {7.0, 1.0}}));
    sign.addRect(6.0, 8.5, 2.0, 3.5);
    sign.addRect(3.5, 12.0, 7.0, 1.5);
    return sign;
}

QString
elapsed(double seconds)
{
    const auto whole = static_cast<qint64>(std::llround(seconds));
    const qint64 days = whole / 86400, rest = whole % 86400;
    const auto two = [](qint64 v) { return QStringLiteral("%1").arg(v, 2, 10, QLatin1Char('0')); };
    return (days > 0 ? QStringLiteral("%1d ").arg(days) : QString()) + two(rest / 3600) + u':' + two(rest / 60 % 60) +
           u':' + two(rest % 60);
}

} // namespace

MissionView::MissionView(const QString& pictures, QWidget* parent) : SceneWidget(true, parent), pictures_(pictures) {}

MissionView::~MissionView() = default;

// ------------------------------------------------------------------------------------------------ what to show

void
MissionView::load(MissionData data, bool keepCamera)
{
    scene_.load(std::move(data), keepCamera);
    timeAgain();
    change();
}

void
MissionView::append(const QJsonObject& more, bool follow)
{
    scene_.append(more);
    if (follow && scene_.loaded()) {
        scene_.setFrame(scene_.data().times.rows() - 1);
    }
    change();
}

void
MissionView::setStyle(const QJsonObject& spec)
{
    scene_.setStyle(MissionStyle::read(spec));
    const QJsonObject panel = spec[u"panel"].toObject();
    const auto colour = [&](QStringView name) { return QColor(panel[name].toString()); };
    look_.panel = colour(u"back");
    look_.border = colour(u"border");
    look_.text = colour(u"text");
    look_.muted = colour(u"muted");
    look_.live = colour(u"live");
    look_.font = panel[u"font"].toString();
    look_.mono = panel[u"mono"].toString();
    look_.small = panel[u"small"].toInt(look_.small);
    look_.caption = panel[u"caption"].toInt(look_.caption);
    look_.gap = panel[u"gap"].toInt(look_.gap);
    look_.corner = panel[u"corner"].toInt(look_.corner);
    look_.cornerSmall = panel[u"corner_small"].toInt(look_.cornerSmall);
    styled_ = true;
    change();
}

void
MissionView::setFrame(int frame)
{
    scene_.setFrame(static_cast<std::size_t>(std::max(0, frame)));
    change();
}

void
MissionView::setView(const ViewChoice& view)
{
    scene_.setView(view);
    change();
}

void
MissionView::resetView()
{
    scene_.resetView();
    change();
}

void
MissionView::setCamera(const Vec3& position)
{
    scene_.setCamera(position);
    change();
}

bool
MissionView::setToggle(const QString& name, bool on)
{
    const bool known = scene_.setToggle(name, on);
    change();
    return known;
}

void
MissionView::setTemperatures(const QJsonObject& spec)
{
    scene_.setTemperatures(spec);
    change();
}

void
MissionView::setPlayback(const QString& speed, bool playing)
{
    speed_ = speed;
    playing_ = playing;
    change();
}

void
MissionView::setLive(bool on)
{
    live_ = on;
    change();
}

// ------------------------------------------------------------------------------------------------ pictures

Scene
MissionView::build()
{
    Scene scene = scene_.scene(pixels(size()), ratio(), reduced());
    const QString kind = reduced() ? QStringLiteral("2k") : QStringLiteral("4k");
    scene.bodyPicture = QStringLiteral("%1/%2_%3.jpg").arg(pictures_, scene_.data().bodyPicture, kind);
    scene.starsPicture = QStringLiteral("%1/stars_%2.jpg").arg(pictures_, kind);
    scene.samples = samples();
    asked_.push_back({scene.number, scene_.labels(), timeText(), craftText(), live_});
    return scene;
}

void
MissionView::arrived(std::uint64_t number)
{
    while (!asked_.empty() && asked_.front().number < number) {
        asked_.pop_front();
    }
    if (!asked_.empty() && asked_.front().number == number) {
        shown_ = std::move(asked_.front());
        asked_.pop_front();
    }
}

QImage
MissionView::snapshot(int frame)
{
    if (!ready()) {
        return {};
    }
    scene_.setFrame(static_cast<std::size_t>(std::max(0, frame)));
    return drawNow();
}

QJsonObject
MissionView::state() const
{
    QJsonObject said = scene_.state();
    const auto size = [](QSize of) { return of.isEmpty() ? QJsonValue() : QJsonValue(QJsonArray{of.width(), of.height()}); };
    const QJsonObject drawing = quality();
    for (auto it = drawing.begin(); it != drawing.end(); ++it) {
        said[it.key()] = it.value();
    }
    said[u"earthTexture"] = size(last().body);
    said[u"starsTexture"] = size(last().stars);
    said[u"live"] = live_;
    said[u"badge"] = live_ ? QStringLiteral("LIVE") : QString();
    said[u"hud"] = scene_.loaded() ? QString(timeText() + craftText()) : QString();
    said[u"hudBackground"] = look_.panel.name();
    said[u"clear"] = scene_.style().space.name();
    return said;
}

// ------------------------------------------------------------------------------------------------ over the picture

QString
MissionView::timeText() const
{
    const MissionData& data = scene_.data();
    const double at = data.times.number(scene_.frame());
    const auto moment =
      QDateTime::fromMSecsSinceEpoch(static_cast<qint64>(std::floor(data.epochMs + at * 1000.0)), QTimeZone::UTC);
    const QString speed =
      speed_.isEmpty() ? QString() : QStringLiteral("  ") + speed_ + (playing_ ? QString() : QStringLiteral(" (paused)"));
    return moment.toString(QStringLiteral("yyyy-MM-ddTHH:mm:ssZ")) + QStringLiteral("\nT+") +
           elapsed(at - data.times.values.front()) + speed;
}

QString
MissionView::craftText() const
{
    if (!scene_.view().atCraft()) {
        return {};
    }
    const CraftData& craft = scene_.data().crafts[scene_.view().craft];
    const std::size_t frame = scene_.frame();
    QString text = u'\n' + craft.name;
    if (!craft.altitudes.empty()) {
        text += QStringLiteral("  altitude %1 km").arg(craft.altitudes.number(frame), 0, 'f', 1);
    }
    return text + QStringLiteral("  speed %1 km/s").arg(length(craft.velocities.vector(frame)), 0, 'f', 3);
}

void
MissionView::paintPanel(QPainter& painter, const QRectF& box, int corner) const
{
    painter.setPen(look_.border);
    painter.setBrush(look_.panel);
    painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), corner, corner);
}

void
MissionView::paintTime(QPainter& painter) const
{
    QFont mono(look_.mono);
    mono.setPixelSize(look_.small);
    QFont strong(look_.font);
    strong.setPixelSize(look_.small);
    strong.setWeight(QFont::DemiBold);
    const QFontMetricsF metrics(mono), badge(strong);
    const QStringList lines = shown_.time.split(u'\n') + shown_.craft.split(u'\n', Qt::SkipEmptyParts);
    const double lineHeight = look_.small + 2.0 * look_.gap;
    const double liveWidth = shown_.live ? badge.horizontalAdvance(QStringLiteral("LIVE")) + 4.0 * look_.gap : 0.0;
    double wide = 0.0;
    for (qsizetype k = 0; k < lines.size(); ++k) {
        wide = std::max(wide, metrics.horizontalAdvance(lines[k]) + (k == 1 ? liveWidth : 0.0));
    }
    const double left = 3.0 * look_.gap, inner = 3.0 * look_.gap;
    const QRectF box(left, left, wide + 2.0 * inner + 2.0,
                     lineHeight * static_cast<double>(lines.size()) + 4.0 * look_.gap + 2.0);
    paintPanel(painter, box, look_.corner);
    double top = box.top() + 2.0 * look_.gap + 1.0;
    painter.setFont(mono);
    for (qsizetype k = 0; k < lines.size(); ++k) {
        painter.setPen(k < 2 ? look_.text : look_.muted);
        painter.drawText(QRectF(box.left() + inner + 1.0, top, wide, lineHeight), Qt::AlignLeft | Qt::AlignVCenter,
                         lines[k]);
        if (k == 1 && shown_.live) {
            const double from = box.left() + inner + 1.0 + metrics.horizontalAdvance(lines[k]) + 2.0 * look_.gap;
            painter.setPen(Qt::NoPen);
            painter.setBrush(look_.live);
            const QRectF place(from, top + 1.0, liveWidth - 2.0 * look_.gap, lineHeight - 2.0);
            painter.drawRoundedRect(place, look_.cornerSmall, look_.cornerSmall);
            painter.setPen(look_.text);
            painter.setFont(strong);
            painter.drawText(place, Qt::AlignCenter, QStringLiteral("LIVE"));
            painter.setFont(mono);
        }
        top += lineHeight;
    }
}

void
MissionView::paintLabel(QPainter& painter, const Label& label) const
{
    const QPointF at(label.at.x() * width(), label.at.y() * height());
    const MissionStyle& style = scene_.style();
    if (label.glyph) { // its foot is on the station
        static const QPainterPath kSign = stationSign();
        const double size = style.stationPx / kGlyphBox;
        painter.save();
        painter.translate(at - QPointF(style.stationPx / 2.0, style.stationPx));
        painter.scale(size, size);
        painter.strokePath(kSign, QPen(style.stationOutline, 2.0, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
        painter.fillPath(kSign, label.contact ? style.link : style.station);
        painter.restore();
    }
    if (!label.shown) {
        return;
    }
    QFont font(look_.font);
    font.setPixelSize(look_.caption);
    font.setWeight(QFont::Medium);
    const QFontMetricsF metrics(font);
    const bool dotted = label.kind == Label::Kind::Craft;
    const double dot = dotted ? 3.0 * look_.gap : 0.0;
    const double high = std::ceil(metrics.height()) + 2.0;
    const double left = label.kind == Label::Kind::Station ? style.stationPx / 2.0 + look_.gap : 2.0 * look_.gap;
    const double top = label.kind == Label::Kind::Station ? -style.stationPx - look_.gap : -high / 2.0;
    const QRectF box(at + QPointF(left, top),
                     QSizeF(metrics.horizontalAdvance(label.text) + dot + 2.0 * look_.gap + 2.0, high));
    paintPanel(painter, box, look_.corner);
    if (dotted) {
        painter.setPen(Qt::NoPen);
        painter.setBrush(style.crafts[label.index % style.crafts.size()]);
        painter.drawEllipse(QRectF(box.left() + look_.gap + 1.0, box.center().y() - look_.gap, 2.0 * look_.gap,
                                   2.0 * look_.gap));
    }
    painter.setFont(font);
    painter.setPen(look_.text);
    painter.drawText(box.adjusted(look_.gap + 1.0 + dot, 0.0, 0.0, 0.0), Qt::AlignLeft | Qt::AlignVCenter, label.text);
}

void
MissionView::paintEvent(QPaintEvent*)
{
    QPainter painter(this);
    painter.fillRect(rect(), styled_ ? scene_.style().space : QColor(Qt::black));
    if (!styled_) {
        return;
    }
    QFont font(look_.font);
    font.setPixelSize(look_.small);
    painter.setFont(font);
    paintPicture(painter, rect(), look_.muted);
    if (shown_.number == 0) {
        return;
    }
    painter.setRenderHint(QPainter::Antialiasing);
    for (const Label& label : shown_.labels) {
        if (label.shown || label.glyph) {
            paintLabel(painter, label);
        }
    }
    paintTime(painter);
}

// ------------------------------------------------------------------------------------------------ the user

void
MissionView::mousePressEvent(QMouseEvent* event)
{
    pointer_ = event->position();
    held_ = event->button();
}

void
MissionView::mouseMoveEvent(QMouseEvent* event)
{
    if (held_ == Qt::NoButton) {
        return;
    }
    const QPointF way = event->position() - pointer_;
    pointer_ = event->position();
    const bool shifted = (event->modifiers() & (Qt::ControlModifier | Qt::ShiftModifier | Qt::MetaModifier)) != 0;
    if (held_ == Qt::RightButton || (held_ == Qt::LeftButton && shifted)) {
        scene_.camera().move(way.x(), way.y(), height());
    } else if (held_ == Qt::LeftButton) {
        scene_.camera().turn(way.x(), way.y(), height());
    } else {
        scene_.camera().zoom(-way.y() / 20.0);
    }
    change();
}

void
MissionView::mouseReleaseEvent(QMouseEvent*)
{
    held_ = Qt::NoButton;
}

void
MissionView::mouseDoubleClickEvent(QMouseEvent*)
{
    resetView();
}

void
MissionView::wheelEvent(QWheelEvent* event)
{
    const double angle = event->angleDelta().y() != 0 ? event->angleDelta().y() : event->angleDelta().x();
    scene_.camera().zoom(angle / kWheelStep);
    change();
    event->accept();
}

} // namespace sms
