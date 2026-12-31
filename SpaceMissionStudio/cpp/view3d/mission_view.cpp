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

#include <QApplication>
#include <QDateTime>
#include <QHelpEvent>
#include <QJsonArray>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QTimeZone>
#include <QToolTip>

namespace sms {

namespace {

constexpr double kWheelStep = 120.0;  // Qt's angle of one step of a mouse wheel
constexpr std::size_t kFirstValues = 6; // the values of the closed card (decision VAL-10)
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

/// A target's sign: a ring, open until a camera has seen the place, with a cross around it while one does.
void
paintTarget(QPainter& painter, const Label& label, const QPointF& at, const MissionStyle& style)
{
    const double r = style.targetPx * (label.contact || label.picked ? 0.4 : 0.28);
    QPainterPath sign;
    sign.addEllipse(at, r, r);
    if (label.contact || label.picked) {
        for (const QPointF& way : {QPointF(1, 0), QPointF(0, 1), QPointF(-1, 0), QPointF(0, -1)}) {
            sign.moveTo(at + way * r * 0.6);
            sign.lineTo(at + way * r * 1.7);
        }
    }
    const QColor colour = label.contact ? style.link : style.station;
    painter.strokePath(sign, QPen(style.stationOutline, 4.0, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    painter.strokePath(sign, QPen(colour, 1.6, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    if (label.covered) {
        QPainterPath full;
        full.addEllipse(at, r * 0.55, r * 0.55);
        painter.fillPath(full, colour);
    }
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

/// What stands at the left of `row`: under a heading of its own group, a shorter name does.
const QString&
nameOf(const ValueRow& row, bool open)
{
    return open && !row.label.isEmpty() ? row.label : row.name;
}

/// The rows that the section `sheet` has, `open` or not: a remark in place of values is always one of them.
std::vector<const ValueRow*>
drawnRows(const ValueSheet& sheet, bool open)
{
    std::vector<const ValueRow*> rows;
    for (const ValueRow& row : sheet.rows) {
        if (open || sheet.remark || !row.brief.isEmpty()) {
            rows.push_back(&row);
        }
    }
    return rows;
}

/// A sheet as `state()` gives it: all its rows, and in `drawn` those that the section shows; `box`: where it is drawn,
/// empty where the view has no room for it.
QJsonObject
described(const ValueSheet& sheet, const QRectF& box, bool open)
{
    QJsonArray rows, seen;
    for (const ValueRow& row : sheet.rows) {
        rows.append(QJsonArray{row.name, row.value, row.unit});
    }
    for (const ValueRow* row : drawnRows(sheet, open)) {
        seen.append(QJsonArray{nameOf(*row, open), open ? row->value : row->brief, row->unit});
    }
    const QJsonArray place{box.x(), box.y(), box.width(), box.height()};
    return {{QStringLiteral("title"), sheet.title},
            {QStringLiteral("frame"), sheet.frame},
            {QStringLiteral("rows"), rows},
            {QStringLiteral("open"), open},
            {QStringLiteral("details"), sheet.key},
            {QStringLiteral("drawn"), seen},
            {QStringLiteral("box"), box.isEmpty() ? QJsonValue() : QJsonValue(place)}};
}

} // namespace

MissionView::MissionView(const QString& pictures, QWidget* parent) : SceneWidget(true, parent), pictures_(pictures)
{
    setMouseTracking(true); // the section under the pointer
}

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
    if (scene_.view().atCraft()) {
        valuesOf_ = scene_.view().craft;
    }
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
    bool known = true;
    if (name == u"orbitValues") {
        orbitValues_ = on;
    } else if (name == u"attitudeValues") {
        attitudeValues_ = on;
    } else if (name == u"systemsValues") {
        systemsValues_ = on;
    } else if (name == u"orbitDetails") {
        orbitDetails_ = on;
    } else if (name == u"attitudeDetails") {
        attitudeDetails_ = on;
    } else if (name == u"systemsDetails") {
        systemsDetails_ = on;
    } else {
        known = scene_.setToggle(name, on);
    }
    change();
    return known;
}

void
MissionView::setValues(int craft, const QString& reference)
{
    valuesOf_ = static_cast<std::size_t>(std::max(0, craft));
    reference_ = referenceNamed(reference);
    change();
}

void
MissionView::setTemperatures(const QJsonObject& spec)
{
    scene_.setTemperatures(spec);
    change();
}

void
MissionView::setTargets(const QJsonObject& spec)
{
    scene_.setTargets(spec);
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
    if (!scene_.data().bodyPicture.isEmpty()) {
        scene.bodySquares = QStringLiteral("%1/%2_tiles").arg(pictures_, scene_.data().bodyPicture);
        scene.bodyRadius = scene_.data().bodyRadius;
        scene.bodyFlattening = scene_.data().flattening;
    }
    scene.reduced = reduced();
    scene.samples = samples();
    asked_.push_back({scene.number, scene_.labels(), timeText(), craftText(), live_, valuesCraft(), valueSheets()});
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
    const Globe::Said& globe = last().globe;
    said[u"squares"] = QJsonObject{{QStringLiteral("level"), globe.level}, {QStringLiteral("drawn"), globe.pictures},
                                   {QStringLiteral("waiting"), globe.waiting}, {QStringLiteral("kept"), globe.kept}};
    said[u"live"] = live_;
    said[u"badge"] = live_ ? QStringLiteral("LIVE") : QString();
    said[u"hud"] = QString();
    said[u"values"] = QJsonValue();
    if (scene_.loaded()) {
        const Overlay now{0, {}, timeText(), craftText(), live_, valuesCraft(), valueSheets()};
        const std::vector<SheetPlace> at = places(now);
        said[u"hud"] = hud(now, orbitValues_ && !at.empty());
        QJsonArray sheets;
        for (std::size_t k = 0; k < now.sheets.size(); ++k) {
            sheets.append(described(now.sheets[k], k < at.size() ? at[k].box : QRectF(), k < at.size() && at[k].open));
        }
        said[u"values"] = QJsonObject{{QStringLiteral("craft"), scene_.data().crafts[now.valuesOf].name},
                                      {QStringLiteral("sheets"), sheets}};
    }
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

std::size_t
MissionView::valuesCraft() const
{
    return std::min(valuesOf_, scene_.data().crafts.size() - 1);
}

std::vector<ValueSheet>
MissionView::valueSheets() const
{
    const MissionData& data = scene_.data();
    const std::size_t craft = valuesCraft(), frame = scene_.frame();
    std::vector<ValueSheet> sheets;
    if (orbitValues_) {
        sheets.push_back(orbitSheet(data, craft, frame));
        sheets.back().open = orbitDetails_;
    }
    if (attitudeValues_) {
        ValueSheet sheet = attitudeSheet(data, craft, frame, reference_);
        sheet.open = attitudeDetails_;
        if (sheets.empty() || !sheet.remark) { // a run without attitude: only for one who asks for nothing else
            sheets.push_back(std::move(sheet));
        }
    }
    if (systemsValues_) {
        ValueSheet sheet = systemsSheet(data, craft, frame);
        sheet.open = systemsDetails_;
        if (!sheet.rows.empty()) {
            sheets.push_back(std::move(sheet));
        }
    }
    firstValues(sheets, kFirstValues);
    return sheets;
}

QString
MissionView::hud(const Overlay& over, bool orbitShown) const
{
    return orbitShown ? over.time : over.time + over.craft;
}

QFont
MissionView::words(int weight) const
{
    QFont font(look_.font);
    font.setPixelSize(look_.small);
    font.setWeight(static_cast<QFont::Weight>(weight));
    return font;
}

QFont
MissionView::digits() const
{
    QFont font(look_.mono);
    font.setPixelSize(look_.small);
    return font;
}

double
MissionView::sheetHeight(const ValueSheet& sheet, bool open, bool first) const
{
    double high = 4.0 * look_.gap + rowHeight(); // the room above and below, and the heading
    if (first) {                                 // whose values these are
        high += rowHeight() + 2.0 * look_.gap;
    }
    for (const ValueRow* row : drawnRows(sheet, open)) {
        high += rowHeight() + (!open || row->group.isEmpty() ? 0.0 : rowHeight() + 2.0 * look_.gap);
    }
    return high;
}

std::vector<MissionView::SheetPlace>
MissionView::places(const Overlay& over) const
{
    std::vector<SheetPlace> out;
    if (over.sheets.empty()) {
        return out;
    }
    const double margin = 3.0 * look_.gap, inner = 3.0 * look_.gap, between = 4.0 * look_.gap;
    const QFontMetricsF plain(words(QFont::Normal)), strong(words(QFont::DemiBold)), mono(digits());
    const double unitWidth = std::max(plain.horizontalAdvance(QStringLiteral("km/s")),
                                      plain.horizontalAdvance(QStringLiteral("deg/s")));
    // Under the time, which has two lines while the orbit's section stands for the third.
    const auto lines = static_cast<double>(hud(over, orbitValues_).split(u'\n').size());
    const double first = margin + lineHeight() * lines + 4.0 * look_.gap + 2.0 + 2.0 * look_.gap;
    // One set of columns for all rows, also those of a closed section: the card keeps its width when one is opened,
    // and with room for the widest number there usually is, while the values change.
    SheetPlace columns;
    columns.values = mono.horizontalAdvance(QStringLiteral("-000000.000"));
    double wide = strong.horizontalAdvance(scene_.data().crafts[over.valuesOf].name);
    for (const ValueSheet& sheet : over.sheets) {
        wide = std::max(wide, strong.horizontalAdvance(sheet.heading) + between + plain.horizontalAdvance(sheet.note));
        for (const ValueRow& row : sheet.rows) {
            const double name = std::max(plain.horizontalAdvance(nameOf(row, true)),
                                         row.rank < 0.0 ? 0.0 : plain.horizontalAdvance(row.name));
            wide = std::max(wide, plain.horizontalAdvance(row.group) + between + plain.horizontalAdvance(row.note));
            if (row.value.isEmpty()) {
                wide = std::max(wide, name);
                continue;
            }
            columns.names = std::max(columns.names, name);
            if (row.words) { // over the numbers and their units
                continue;
            }
            columns.values = std::max(columns.values, mono.horizontalAdvance(row.value));
        }
    }
    const double table = columns.names + between + columns.values + 2.0 * look_.gap + unitWidth;
    columns.names += std::max(0.0, wide - table);
    const double outer = std::ceil(gutter() + std::max(wide, table) + 2.0 * inner + 2.0);
    const auto fits = [&](const QRectF& box) { return box.bottom() + margin <= height() && box.right() + margin <= width(); };
    for (const ValueSheet& sheet : over.sheets) {
        SheetPlace place = columns;
        const auto tried = [&](bool open) {
            const double high = sheetHeight(sheet, open, out.empty());
            place.open = open;
            place.under = !out.empty();
            place.box = QRectF(margin, out.empty() ? first : out.back().box.bottom(), outer, high);
            if (!out.empty() && !fits(place.box)) { // on a card of its own
                place.under = false;
                place.box = QRectF(out.back().box.right() + 2.0 * look_.gap, first, outer, high);
            }
            return fits(place.box);
        };
        if (!(sheet.open && sheet.more() && tried(true)) && !tried(false)) {
            break;
        }
        out.push_back(place);
    }
    return out;
}

void
MissionView::paintSheets(QPainter& painter, const std::vector<SheetPlace>& at) const
{
    for (std::size_t k = 0; k < at.size(); ++k) {
        QRectF card = at[k].box;
        if (at[k].under) {
            continue;
        }
        for (std::size_t next = k + 1; next < at.size() && at[next].under; ++next) {
            card = card.united(at[next].box);
        }
        paintPanel(painter, card, look_.corner);
    }
    for (std::size_t k = 0; k < at.size(); ++k) {
        paintSheet(painter, shown_.sheets[k], at[k], static_cast<int>(k) == lit_);
    }
}

void
MissionView::paintSheet(QPainter& painter, const ValueSheet& sheet, const SheetPlace& place, bool lit) const
{
    const double inner = 3.0 * look_.gap + 1.0;
    const double edge = place.box.left() + inner, left = edge + gutter(), right = place.box.right() - inner;
    double top = place.box.top() + 1.5 * look_.gap;
    const auto put = [&](double from, double to, Qt::Alignment side, const QFont& font, const QColor& colour,
                         const QString& text) {
        painter.setFont(font);
        painter.setPen(colour);
        painter.drawText(QRectF(from, top, to - from, rowHeight()), side | Qt::AlignVCenter, text);
    };
    const QFont plain = words(QFont::Normal), strong = words(QFont::DemiBold), mono = digits();
    if (&sheet == &shown_.sheets.front()) { // whose values these are, with the colour of its orbit
        const std::vector<QColor>& colours = scene_.style().crafts;
        top += look_.gap;
        painter.setPen(Qt::NoPen);
        painter.setBrush(colours[shown_.valuesOf % colours.size()]);
        painter.drawEllipse(QRectF(edge, top + rowHeight() / 2.0 - look_.gap, 2.0 * look_.gap, 2.0 * look_.gap));
        put(left, right, Qt::AlignLeft, strong, look_.text, scene_.data().crafts[shown_.valuesOf].name);
        top += rowHeight() + look_.gap;
    }
    if (sheet.more()) { // a chevron, to the right or down
        const QPointF middle(edge + look_.gap, top + rowHeight() / 2.0);
        const double half = 0.75 * look_.gap, deep = 0.5 * half;
        const QPolygonF sign = place.open ? QPolygonF{middle + QPointF(-half, -deep), middle + QPointF(0.0, deep), middle + QPointF(half, -deep)}
                                          : QPolygonF{middle + QPointF(-deep, -half), middle + QPointF(deep, 0.0), middle + QPointF(-deep, half)};
        painter.setBrush(Qt::NoBrush);
        painter.setPen(QPen(lit ? look_.text : look_.muted, 1.5, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
        painter.drawPolyline(sign);
    }
    put(left, right, Qt::AlignLeft, strong, look_.text, sheet.heading);
    put(left, right, Qt::AlignRight, plain, look_.muted, sheet.note);
    top += rowHeight();
    const double numbers = left + place.names + 4.0 * look_.gap;
    const double units = numbers + place.values + 2.0 * look_.gap;
    for (const ValueRow* row : drawnRows(sheet, place.open)) {
        if (place.open && !row->group.isEmpty()) {
            top += 2.0 * look_.gap;
            put(left, right, Qt::AlignLeft, plain, look_.text, row->group);
            put(left, right, Qt::AlignRight, plain, look_.muted, row->note);
            top += rowHeight();
        }
        put(left, right, Qt::AlignLeft, plain, look_.muted, nameOf(*row, place.open));
        if (row->words) {
            const QString text = place.open ? row->value : row->brief;
            put(numbers, right, Qt::AlignRight, plain, look_.text,
                QFontMetricsF(plain).elidedText(text, Qt::ElideRight, right - numbers));
        } else if (!row->value.isEmpty()) {
            put(numbers, numbers + place.values, Qt::AlignRight, mono, look_.text, place.open ? row->value : row->brief);
            put(units, place.box.right(), Qt::AlignLeft, plain, look_.muted, row->unit);
        }
        top += rowHeight();
    }
}

void
MissionView::paintTime(QPainter& painter, const QString& text, double atLeast) const
{
    const QFont mono = digits(), strong = words(QFont::DemiBold);
    const QFontMetricsF metrics(mono), badge(strong);
    const QStringList lines = text.split(u'\n');
    const double high = lineHeight();
    const double liveWidth = shown_.live ? badge.horizontalAdvance(QStringLiteral("LIVE")) + 4.0 * look_.gap : 0.0;
    double wide = 0.0;
    for (qsizetype k = 0; k < lines.size(); ++k) {
        wide = std::max(wide, metrics.horizontalAdvance(lines[k]) + (k == 1 ? liveWidth : 0.0));
    }
    const double left = 3.0 * look_.gap, inner = 3.0 * look_.gap;
    const QRectF box(left, left, std::max(wide + 2.0 * inner + 2.0, atLeast),
                     high * static_cast<double>(lines.size()) + 4.0 * look_.gap + 2.0);
    paintPanel(painter, box, look_.corner);
    double top = box.top() + 2.0 * look_.gap + 1.0;
    painter.setFont(mono);
    for (qsizetype k = 0; k < lines.size(); ++k) {
        painter.setPen(k < 2 ? look_.text : look_.muted);
        painter.drawText(QRectF(box.left() + inner + 1.0, top, wide, high), Qt::AlignLeft | Qt::AlignVCenter,
                         lines[k]);
        if (k == 1 && shown_.live) {
            const double from = box.left() + inner + 1.0 + metrics.horizontalAdvance(lines[k]) + 2.0 * look_.gap;
            painter.setPen(Qt::NoPen);
            painter.setBrush(look_.live);
            const QRectF place(from, top + 1.0, liveWidth - 2.0 * look_.gap, high - 2.0);
            painter.drawRoundedRect(place, look_.cornerSmall, look_.cornerSmall);
            painter.setPen(look_.text);
            painter.setFont(strong);
            painter.drawText(place, Qt::AlignCenter, QStringLiteral("LIVE"));
            painter.setFont(mono);
        }
        top += high;
    }
}

void
MissionView::paintLabel(QPainter& painter, const Label& label) const
{
    const QPointF at(label.at.x() * width(), label.at.y() * height());
    const MissionStyle& style = scene_.style();
    if (label.glyph && label.kind == Label::Kind::Target) {
        paintTarget(painter, label, at, style);
    } else if (label.glyph) { // its foot is on the station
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
    const double beside = label.kind == Label::Kind::Station ? style.stationPx / 2.0 + look_.gap : 2.0 * look_.gap;
    const double left = label.kind == Label::Kind::Target ? style.targetPx : beside;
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
    const std::vector<SheetPlace> at = places(shown_);
    paintTime(painter, hud(shown_, orbitValues_ && !at.empty()), at.empty() ? 0.0 : at.front().box.width());
    paintSheets(painter, at);
}

// ------------------------------------------------------------------------------------------------ the user

int
MissionView::sheetAt(const QPointF& at) const
{
    if (!styled_ || shown_.number == 0) {
        return -1;
    }
    const std::vector<SheetPlace> all = places(shown_);
    for (std::size_t k = 0; k < all.size(); ++k) {
        if (all[k].box.contains(at) && shown_.sheets[k].more()) {
            return static_cast<int>(k);
        }
    }
    return -1;
}

void
MissionView::light(int sheet)
{
    if (sheet == lit_) {
        return;
    }
    lit_ = sheet;
    if (sheet < 0) {
        unsetCursor();
    } else {
        setCursor(Qt::PointingHandCursor);
    }
    update();
}

bool
MissionView::event(QEvent* event)
{
    if (event->type() == QEvent::ToolTip) {
        const auto* help = static_cast<QHelpEvent*>(event);
        if (const int sheet = sheetAt(help->pos()); sheet >= 0) {
            QToolTip::showText(help->globalPos(), shown_.sheets[static_cast<std::size_t>(sheet)].help, this);
            return true;
        }
        QToolTip::hideText();
    }
    return SceneWidget::event(event);
}

void
MissionView::mousePressEvent(QMouseEvent* event)
{
    pointer_ = event->position();
    held_ = event->button();
    pressed_.reset();
    if (held_ == Qt::LeftButton && sheetAt(pointer_) >= 0) {
        pressed_ = pointer_;
    }
}

void
MissionView::mouseMoveEvent(QMouseEvent* event)
{
    if (held_ == Qt::NoButton) {
        light(sheetAt(event->position()));
        return;
    }
    if (pressed_) { // a click with a shaking hand is still a click; more than that turns the view
        if ((event->position() - *pressed_).manhattanLength() < QApplication::startDragDistance()) {
            return;
        }
        pressed_.reset();
        light(-1);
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
MissionView::mouseReleaseEvent(QMouseEvent* event)
{
    held_ = Qt::NoButton;
    if (!pressed_) {
        return;
    }
    const int sheet = sheetAt(*pressed_);
    pressed_.reset();
    if (event->button() == Qt::LeftButton && sheet >= 0) {
        const QString key = shown_.sheets[static_cast<std::size_t>(sheet)].key;
        const bool open = !shown_.sheets[static_cast<std::size_t>(sheet)].open;
        setToggle(key, open);
        if (onDetails) {
            onDetails(key, open);
        }
    }
}

void
MissionView::leaveEvent(QEvent* event)
{
    light(-1);
    SceneWidget::leaveEvent(event);
}

void
MissionView::mouseDoubleClickEvent(QMouseEvent* event)
{
    if (sheetAt(event->position()) >= 0) { // two clicks on a section are two clicks
        mousePressEvent(event);
        return;
    }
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
