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
#include "model_figure.h"

#include "template_text.h"

#include <QFontMetricsF>
#include <QJsonArray>
#include <QLinearGradient>
#include <QPainter>
#include <QPainterPath>
#include <QTextDocument>

#include <cmath>
#include <numbers>

namespace sms {

namespace {

constexpr double kRoom = 1.0 / 32.0; // [-] of the model's size, free on each side of it in its box
constexpr double kBoxSize = 0.9;     // a cube is this large in the view's units: whole at Plotly's first distance
constexpr double kFarthest = 100.0;  // the view's units
constexpr double kNearestZoom = 0.02;
constexpr double kFarthestZoom = 40.0;
constexpr double kDash = 0.025; // a dash and the gap after it, in the view's units
constexpr double kGap = 0.015;
constexpr double kReach = 4.0;       // [px] a line or marker is found this far from it
constexpr double kInFront = 0.01;    // [-] of the distance a line or marker may be behind a face and still be found
constexpr int kMarks = 5;            // on the box's longest side
constexpr double kMarkRoom = 34.0;   // [px] between two marks with their numbers
constexpr double kWordsAway = 5.0;   // [px] between an axis, its numbers and its title
constexpr double kTitleWide = 110.0; // [px] of a title in lines
constexpr double kLeastAxis = 40.0;  // [px] an axis seen from its end has no numbers
constexpr double kSwatch = 22.0;     // [px] a line in the legend
constexpr double kGapWords = 6.0;    // [px] between a line in the legend and its name
constexpr double kBarWidth = 18.0;   // [px]

double
part(const Vec3& v, std::size_t axis)
{
    return axis == 0 ? v.x : axis == 1 ? v.y : v.z;
}

double&
part(Vec3& v, std::size_t axis)
{
    return axis == 0 ? v.x : axis == 1 ? v.y : v.z;
}

Vec3
vectorOf(const QJsonValue& list)
{
    return { list[0].toDouble(), list[1].toDouble(), list[2].toDouble() };
}

bool
isPoint(const Vec3& v)
{
    return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
}

std::span<const double>
arrayOf(const QJsonValue& value, const std::vector<std::span<const double>>& arrays)
{
    const int k = value[u"array"].toInt(-1);
    return k >= 0 && static_cast<std::size_t>(k) < arrays.size() ? arrays[static_cast<std::size_t>(k)]
                                                                 : std::span<const double>{};
}

QStringList
textsOf(const QJsonValue& list)
{
    QStringList texts;
    for (const QJsonValue& text : list.toArray()) {
        texts << text.toString();
    }
    return texts;
}

std::vector<std::uint32_t>
wholeNumbers(std::span<const double> values)
{
    return { values.begin(), values.end() };
}

Dot
dotOf(const QString& name)
{
    return name == u"diamond" ? Dot::Diamond : name == u"ring" ? Dot::Ring : name == u"cross" ? Dot::Cross : Dot::Disc;
}

/// A step of 1, 2 or 5 times a power of ten that gives about `wanted` marks over `span`.
double
niceStep(double span, int wanted)
{
    const double raw = span / std::max(1, wanted);
    const double power = std::pow(10.0, std::floor(std::log10(raw)));
    for (const double factor : { 1.0, 2.0, 5.0 }) {
        if (factor * power >= 0.999 * raw) {
            return factor * power;
        }
    }
    return 10.0 * power;
}

/// `<br>` and `<b>` as in Plotly's texts.
class Words
{
  public:
    Words(const QString& text, const QFont& font, const QColor& ink)
    {
        page_.setDocumentMargin(0.0);
        page_.setDefaultFont(font);
        page_.setHtml(QStringLiteral("<span style=\"color:%1; white-space:pre-wrap\">%2</span>").arg(ink.name(), text));
    }
    QSizeF
    size() const
    {
        return { page_.idealWidth(), page_.size().height() };
    }
    void
    paint(QPainter& painter, QPointF topLeft)
    {
        painter.save();
        painter.translate(topLeft);
        page_.drawContents(&painter);
        painter.restore();
    }

  private:
    QTextDocument page_;
};

/// Not std::hypot: compiled on a new system it needs that system's C library.
double
lengthOf(QPointF way)
{
    return std::sqrt(QPointF::dotProduct(way, way));
}

/// The distance from `p` to the piece from `a` to `b`, and how far along it the nearest point is, 0 to 1.
std::pair<double, double>
toPiece(QPointF p, QPointF a, QPointF b)
{
    const QPointF way = b - a;
    const double square = QPointF::dotProduct(way, way);
    const double along = square > 0.0 ? std::clamp(QPointF::dotProduct(p - a, way) / square, 0.0, 1.0) : 0.0;
    const QPointF off = p - (a + way * along);
    return { lengthOf(off), along };
}

/// A line of sight in the view's units, with its start in the camera or, with parallel rays, beside it.
struct Sight
{
    Vec3 from;
    Vec3 way;
};

double
halfHeight(const Camera& camera)
{
    return std::tan(camera.fieldOfView * std::numbers::pi / 360.0);
}

Sight
sightOf(QPointF at, QSizeF size, const Camera& camera)
{
    const Turn axes = camera.axes();
    const double half = halfHeight(camera);
    const double x = (2.0 * at.x() / size.width() - 1.0) * half * size.width() / size.height();
    const double y = (1.0 - 2.0 * at.y() / size.height()) * half;
    if (!camera.parallel) {
        return { camera.position, axes * unit(Vec3{ x, y, -1.0 }) };
    }
    const double away = length(camera.position - camera.target);
    return { camera.position + axes * Vec3{ x * away, y * away, kFarthest }, axes * Vec3{ 0.0, 0.0, -1.0 } };
}

/// How far along the sight it meets the triangle; negative: not at all.
double
meets(const Sight& sight, const Vec3& a, const Vec3& b, const Vec3& c)
{
    const Vec3 ab = b - a, ac = c - a;
    const Vec3 p = cross(sight.way, ac);
    const double across = dot(ab, p);
    if (across == 0.0) {
        return -1.0;
    }
    const Vec3 t = sight.from - a;
    const double u = dot(t, p) / across;
    if (u < 0.0 || u > 1.0) {
        return -1.0;
    }
    const Vec3 q = cross(t, ab);
    const double v = dot(sight.way, q) / across;
    return v < 0.0 || u + v > 1.0 ? -1.0 : dot(ac, q) / across;
}

} // namespace

std::optional<QPointF>
project(const Vec3& point, QSizeF size, const Camera& camera)
{
    const Vec3 seen = camera.axes().back() * (point - camera.position);
    const double away = camera.parallel ? length(camera.position - camera.target) : -seen.z;
    if (away <= 1.0e-6 || !isPoint(point)) {
        return {};
    }
    const double reach = away * halfHeight(camera);
    return QPointF(0.5 * (size.width() + seen.x / reach * size.height()), 0.5 * size.height() * (1.0 - seen.y / reach));
}

QString
ModelTrace::textOf(std::size_t k) const
{
    const auto which = static_cast<qsizetype>(k < text.size() ? text[k] : 0);
    return which < texts.size() ? texts[which] : QString();
}

// ------------------------------------------------------------------------------------------------ reading

ModelFigure::ModelFigure(const QJsonObject& spec, const Arrays& arrays, int lastShape)
    : first_(lastShape + 1)
    , shape_(lastShape)
{
    const auto colour = [&](QStringView name) { return QColor(spec[name].toString()); };
    background_ = colour(u"background");
    ink_ = colour(u"ink");
    muted_ = colour(u"muted");
    raised_ = colour(u"raised");
    border_ = colour(u"border");
    caption_ = spec[u"caption"].toString();
    title_ = spec[u"title"].toString();
    titleSize_ = spec[u"titleSize"].toInt();
    top_ = spec[u"top"].toDouble();
    bottom_ = spec[u"bottom"].toDouble();
    revision_ = spec[u"revision"].toString();
    camera_.position = vectorOf(spec[u"camera"][u"eye"]);
    camera_.target = vectorOf(spec[u"camera"][u"center"]);
    camera_.up = vectorOf(spec[u"camera"][u"up"]);
    camera_.parallel = spec[u"parallel"].toBool();
    camera_.farthest = kFarthest;
    camera_.nearestZoom = kNearestZoom;
    camera_.farthestZoom = kFarthestZoom;
    const QJsonArray traces = spec[u"traces"].toArray();
    measure(traces, arrays);
    for (const QJsonValue& trace : traces) {
        readTrace(trace.toObject(), arrays);
    }
    for (const QJsonValue& note : spec[u"notes"].toArray()) {
        notes_.push_back({ inView(vectorOf(note[u"at"])),
                           note[u"text"].toString(),
                           { note[u"offset"][0].toDouble(), note[u"offset"][1].toDouble() },
                           QColor(note[u"border"].toString()) });
    }
    if (spec.contains(u"bar")) {
        readBar(spec[u"bar"].toObject());
    }
    if (spec.contains(u"axes")) {
        makeAxes(spec[u"axes"].toObject());
    }
}

/// The box around everything, and the view's units.
void
ModelFigure::measure(const QJsonArray& traces, const Arrays& arrays)
{
    constexpr double kNone = std::numeric_limits<double>::infinity();
    low_ = { kNone, kNone, kNone };
    high_ = { -kNone, -kNone, -kNone };
    for (const QJsonValue& trace : traces) {
        const std::span<const double> points = arrayOf(trace[u"points"], arrays);
        for (std::size_t k = 0; k + 2 < points.size(); k += 3) {
            const Vec3 p{ points[k], points[k + 1], points[k + 2] };
            if (isPoint(p)) {
                low_ = { std::min(low_.x, p.x), std::min(low_.y, p.y), std::min(low_.z, p.z) };
                high_ = { std::max(high_.x, p.x), std::max(high_.y, p.y), std::max(high_.z, p.z) };
            }
        }
    }
    if (low_.x > high_.x) {
        low_ = { -1.0, -1.0, -1.0 };
        high_ = { 1.0, 1.0, 1.0 };
    }
    const Vec3 across = high_ - low_;
    const double largest = std::max({ across.x, across.y, across.z });
    const double room = largest > 0.0 ? kRoom * largest : 1.0;
    low_ = low_ - Vec3{ room, room, room };
    high_ = high_ + Vec3{ room, room, room };
    centre_ = (low_ + high_) * 0.5;
    scale_ = length(high_ - low_) / std::sqrt(3.0) / kBoxSize;
}

int
ModelFigure::add(Part part, std::vector<float> values, std::vector<std::uint32_t> triangles)
{
    changes_.push_back({ ++shape_, part, 0, std::move(values), std::move(triangles) });
    return shape_;
}

int
ModelFigure::add(Strokes strokes)
{
    const int made = add(Part::Position, std::move(strokes.position), std::move(strokes.triangles));
    changes_.push_back({ made, Part::Normal, 0, std::move(strokes.normal), {} });
    changes_.push_back({ made, Part::Colour, 0, std::move(strokes.colour), {} });
    changes_.push_back({ made, Part::Texture, 0, std::move(strokes.texture), {} });
    changes_.push_back({ made, Part::Along, 0, std::move(strokes.along), {} });
    return made;
}

void
ModelFigure::readTrace(const QJsonObject& spec, const Arrays& arrays)
{
    ModelTrace trace;
    trace.name = spec[u"name"].toString();
    trace.part = spec[u"part"].toString();
    trace.works = textsOf(spec[u"works"]);
    trace.elements = spec[u"elements"].toBool();
    trace.texts = textsOf(spec[u"texts"]);
    trace.text = wholeNumbers(arrayOf(spec[u"text"], arrays));
    trace.hover = spec[u"hover"].toString();
    trace.hovers = spec.contains(u"hover");
    trace.inLegend = spec[u"legend"].toBool();
    trace.dashed = spec[u"dashed"].toBool();
    trace.dot = dotOf(spec[u"mark"].toString());
    trace.colour = spec.contains(u"colour") ? QColor(spec[u"colour"].toString()) : QColor(Qt::darkGray);
    trace.markerColour = QColor(spec[u"markerColour"].toString());
    const std::span<const double> custom = arrayOf(spec[u"custom"], arrays);
    trace.custom.assign(custom.begin(), custom.end());
    trace.lines = spec[u"lines"].toBool();
    trace.markers = spec[u"markers"].toBool();
    trace.words = spec[u"words"].toBool();
    trace.wordsBelow = spec[u"below"].toBool();
    trace.width = spec[u"width"].toDouble(1.0);
    trace.opacity = spec[u"opacity"].toDouble(1.0);
    trace.ink = QColor(spec[u"ink"].toString());
    if (const QJsonArray sizes = spec[u"sizes"].toArray(); !sizes.isEmpty()) {
        trace.sizes.clear();
        for (const QJsonValue& size : sizes) {
            trace.sizes.push_back(size.toDouble());
        }
    }
    const std::span<const double> points = arrayOf(spec[u"points"], arrays);
    if (trace.hover.contains(u"%{x") || trace.hover.contains(u"%{y") || trace.hover.contains(u"%{z")) {
        trace.own.assign(points.begin(), points.end());
    }
    trace.points.reserve(points.size());
    std::size_t known = 0;
    for (std::size_t k = 0; k + 2 < points.size(); k += 3) {
        const Vec3 p = inView({ points[k], points[k + 1], points[k + 2] });
        trace.points.insert(trace.points.end(),
                            { static_cast<float>(p.x), static_cast<float>(p.y), static_cast<float>(p.z) });
        if (isPoint(p)) {
            trace.middle = trace.middle + p;
            ++known;
        }
    }
    trace.middle = trace.middle * (1.0 / static_cast<double>(std::max<std::size_t>(1, known)));
    Item item;
    item.colour = linear(trace.colour, trace.opacity);
    item.solid = trace.opacity >= 1.0;

    // Corners that are not there would be read by the graphics card.
    trace.triangles = wholeNumbers(arrayOf(spec[u"triangles"], arrays));
    const bool whole = std::all_of(
        trace.triangles.begin(), trace.triangles.end(), [&](std::uint32_t corner) { return corner < trace.count(); });
    if (!whole || trace.triangles.size() % 3 != 0) {
        trace.triangles.clear();
    }
    if (!trace.triangles.empty()) {
        Item faces = item;
        faces.shade = Shade::Facet;
        faces.lighting = vectorOf(spec[u"lighting"]);
        const std::span<const double> colours = arrayOf(spec[u"colours"], arrays);
        if (colours.size() == trace.triangles.size() / 3) { // a colour for each triangle: no corner is shared
            std::vector<std::array<float, 4>> palette;
            for (const QJsonValue& name : spec[u"palette"].toArray()) {
                palette.push_back(linear(QColor(name.toString())));
            }
            std::vector<float> corners, tints;
            corners.reserve(3 * trace.triangles.size());
            tints.reserve(3 * trace.triangles.size());
            for (std::size_t k = 0; k < trace.triangles.size(); ++k) {
                const auto from = trace.points.begin() + 3 * static_cast<std::ptrdiff_t>(trace.triangles[k]);
                corners.insert(corners.end(), from, from + 3);
                const auto which = static_cast<std::size_t>(colours[k / 3]);
                const std::array<float, 4> tint = which < palette.size() ? palette[which] : item.colour;
                tints.insert(tints.end(), tint.begin(), tint.begin() + 3);
            }
            faces.shape = add(Part::Position, std::move(corners));
            changes_.push_back({ faces.shape, Part::Colour, 0, std::move(tints), {} });
            faces.ownColours = true;
        } else {
            faces.shape = add(Part::Position, trace.points, trace.triangles);
        }
        trace.items.push_back(faces);
    }
    if (trace.lines) {
        Strokes strokes;
        double way = 0.0;
        for (std::size_t k = 1; k < trace.count(); ++k) {
            const Vec3 a = trace.point(k - 1), b = trace.point(k);
            if (isPoint(a) && isPoint(b)) {
                strokes.line(a, b, way, item.colour);
                way += length(b - a);
            } else {
                way = 0.0;
            }
        }
        if (!strokes.triangles.empty()) {
            Item line = item;
            line.shade = Shade::Stroke;
            line.sizePx = trace.width;
            if (trace.dashed) {
                line.dash = kDash;
                line.gap = kGap;
            }
            line.shape = add(std::move(strokes));
            trace.items.push_back(line);
        }
    }
    if (trace.markers && trace.count() > 0) {
        Item dots = item;
        dots.shade = Shade::Dots;
        dots.form = Form::Points;
        dots.colour = linear(trace.markerColour, trace.opacity);
        dots.dot = trace.dot;
        dots.shape = add(Part::Position, trace.points);
        dots.count = trace.sizes.size() == 1 ? -1 : 1;
        for (std::size_t k = 0; k < trace.sizes.size(); ++k) {
            dots.first = static_cast<int>(k);
            dots.sizePx = trace.sizes[k];
            if (dots.sizePx > 0.0) {
                trace.items.push_back(dots);
            }
        }
    }
    traces_.push_back(std::move(trace));
}

void
ModelFigure::readBar(const QJsonObject& spec)
{
    ColourBar bar;
    bar.title = spec[u"title"].toString();
    bar.length = spec[u"length"].toDouble(1.0);
    bar.left = spec[u"left"].toBool();
    for (const QJsonValue& stop : spec[u"stops"].toArray()) {
        bar.stops.emplace_back(stop[0].toDouble(), QColor(stop[1].toString()));
    }
    for (const QJsonValue& mark : spec[u"marks"].toArray()) {
        bar.marks.emplace_back(mark[0].toDouble(), mark[1].toString());
    }
    bar_ = std::move(bar);
}

void
ModelFigure::makeAxes(const QJsonObject& spec)
{
    const std::array<float, 4> grid = linear(QColor(spec[u"grid"].toString()));
    const std::array<float, 4> zero = linear(QColor(spec[u"zero"].toString()));
    const Vec3 across = high_ - low_;
    const double largest = std::max({ across.x, across.y, across.z });
    std::array<std::vector<double>, 3> marks; // in the model's units
    for (std::size_t a = 0; a < 3; ++a) {
        const double from = part(low_, a), span = part(across, a);
        const double step = niceStep(span, std::max(2, static_cast<int>(std::lround(kMarks * span / largest))));
        const int digits = std::max(0, static_cast<int>(-std::floor(std::log10(step) + 1.0e-9)));
        ModelAxis axis{ spec[u"titles"][static_cast<qsizetype>(a)].toString(), {} };
        for (double k = std::ceil(from / step); k * step <= from + span; k += 1.0) {
            marks[a].push_back(k * step);
            Vec3 at = centre_;
            part(at, a) = k * step;
            axis.marks.emplace_back(part(inView(at), a), QString::number(k * step + 0.0, 'f', digits));
        }
        axes_.push_back(std::move(axis));
    }
    for (std::size_t a = 0; a < 3; ++a) {
        const std::array<std::size_t, 2> along{ (a + 1) % 3, (a + 2) % 3 };
        for (const std::size_t side : { std::size_t{ 0 }, std::size_t{ 1 } }) {
            Strokes strokes;
            for (const std::size_t k : { std::size_t{ 0 }, std::size_t{ 1 } }) {
                std::vector<double> at = marks[along[k]];
                at.push_back(part(low_, along[k]));
                at.push_back(part(high_, along[k]));
                for (const double value : at) {
                    Vec3 from = side == 0 ? low_ : high_;
                    part(from, along[k]) = value;
                    part(from, along[1 - k]) = part(low_, along[1 - k]);
                    Vec3 to = from;
                    part(to, along[1 - k]) = part(high_, along[1 - k]);
                    strokes.line(inView(from), inView(to), 0.0, value == 0.0 ? zero : grid);
                }
            }
            walls_[a][side] = add(std::move(strokes));
        }
    }
}

// ------------------------------------------------------------------------------------------------ drawing

std::array<std::size_t, 3>
ModelFigure::farSides(const Camera& camera)
{
    const Vec3 from = camera.position - camera.target;
    return { from.x > 0.0 ? 0U : 1U, from.y > 0.0 ? 0U : 1U, from.z > 0.0 ? 0U : 1U };
}

std::vector<Item>
ModelFigure::items(const Camera& camera, double ratio) const
{
    std::vector<Item> all;
    if (!axes_.empty()) {
        const auto sides = farSides(camera);
        for (std::size_t a = 0; a < 3; ++a) {
            Item wall;
            wall.shape = walls_[a][sides[a]];
            wall.shade = Shade::Stroke;
            wall.ownColours = true;
            wall.sizePx = ratio;
            all.push_back(wall);
        }
    }
    std::vector<std::pair<double, const Item*>> clear; // the farthest first
    for (const ModelTrace& trace : traces_) {
        if (trace.hidden) {
            continue;
        }
        for (const Item& item : trace.items) {
            if (item.solid && item.shade != Shade::Dots) {
                all.push_back(item);
                all.back().sizePx *= ratio;
            } else {
                clear.emplace_back(-length(trace.middle - camera.position), &item);
            }
        }
    }
    std::stable_sort(clear.begin(), clear.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    for (const auto& [away, item] : clear) {
        all.push_back(*item);
        all.back().sizePx *= ratio;
    }
    return all;
}

// ------------------------------------------------------------------------------------------------ the pointer

std::optional<Pointed>
ModelFigure::at(QPointF pointer, QSizeF size, const Camera& camera) const
{
    const Sight sight = sightOf(pointer, size, camera);
    std::optional<Pointed> found;
    for (std::size_t n = 0; n < traces_.size(); ++n) { // the nearest face
        const ModelTrace& trace = traces_[n];
        if (!trace.hovers || trace.hidden) {
            continue;
        }
        for (std::size_t t = 0; t < trace.triangles.size(); t += 3) {
            const std::array<Vec3, 3> corners{ trace.point(trace.triangles[t]),
                                               trace.point(trace.triangles[t + 1]),
                                               trace.point(trace.triangles[t + 2]) };
            const double away = meets(sight, corners[0], corners[1], corners[2]);
            if (away <= 0.0 || (found && away >= found->away)) {
                continue;
            }
            const Vec3 hit = sight.from + sight.way * away;
            std::size_t nearest = 0;
            for (const std::size_t k : { std::size_t{ 1 }, std::size_t{ 2 } }) {
                if (length(corners[k] - hit) < length(corners[nearest] - hit)) {
                    nearest = k;
                }
            }
            found = Pointed{ n, trace.triangles[t + nearest], away };
        }
    }
    double best =
        std::numeric_limits<double>::infinity(); // [px] and of the lines and markers, the nearest on the screen
    const double level = length(camera.position - camera.target);
    const double wall = found ? found->away + kInFront * (camera.parallel ? level : found->away) : best;
    for (std::size_t n = 0; n < traces_.size(); ++n) {
        const ModelTrace& trace = traces_[n];
        if (!trace.hovers || trace.hidden || !(trace.lines || trace.markers)) {
            continue;
        }
        std::optional<QPointF> before;
        for (std::size_t k = 0; k < trace.count(); ++k) {
            const Vec3 p = trace.point(k);
            const std::optional<QPointF> here = project(p, size, camera);
            const auto offer = [&](double off, const Vec3& place, std::size_t point) {
                const double away = dot(place - sight.from, sight.way);
                if (off < best && away < wall) {
                    best = off;
                    found = Pointed{ n, point, away };
                }
            };
            if (here && trace.markers) {
                const double off = lengthOf(*here - pointer);
                if (off <= 0.5 * trace.size(k) + kReach) {
                    offer(off, p, k);
                }
            }
            if (here && before && trace.lines) {
                const auto [off, along] = toPiece(pointer, *before, *here);
                if (off <= 0.5 * trace.width + kReach) {
                    const Vec3 a = trace.point(k - 1);
                    offer(off, a + (p - a) * along, along < 0.5 ? k - 1 : k);
                }
            }
            before = here;
        }
    }
    return found;
}

QString
ModelFigure::hoverText(const Pointed& pointed) const
{
    const ModelTrace& trace = traces_[pointed.trace];
    return filled(trace.hover, [&](const QString& name, const QString& format) {
        if (name == u"text") {
            return trace.textOf(pointed.point);
        }
        const std::size_t axis = name == u"x" ? 0 : name == u"y" ? 1 : 2;
        const bool custom = name == u"customdata";
        const std::vector<double>& values = custom ? trace.custom : trace.own;
        const std::size_t k = custom ? pointed.point : 3 * pointed.point + axis;
        return formatted(k < values.size() ? values[k] : std::numeric_limits<double>::quiet_NaN(), format);
    });
}

// ------------------------------------------------------------------------------------------------ over the picture

void
ModelFigure::hideAs(const ModelFigure& before)
{
    for (ModelTrace& trace : traces_) {
        trace.hidden = std::any_of(before.traces_.begin(), before.traces_.end(), [&](const ModelTrace& other) {
            return other.hidden && other.name == trace.name;
        });
    }
}

/// The entries of the legend with their places: in rows, the last one at the picture.
std::vector<std::pair<std::size_t, QRectF>>
ModelFigure::legend(double wide, const QFont& font) const
{
    const QFontMetricsF metrics(font);
    const double high = metrics.height() + kGapWords;
    std::vector<std::pair<std::size_t, QRectF>> entries;
    QPointF at(kGapWords, 0.0);
    for (std::size_t k = 0; k < traces_.size(); ++k) {
        if (!traces_[k].inLegend) {
            continue;
        }
        const double needs = kSwatch + 3.0 * kGapWords + metrics.horizontalAdvance(traces_[k].name);
        if (at.x() > kGapWords && at.x() + needs > wide) {
            at = { kGapWords, at.y() + high };
        }
        entries.emplace_back(k, QRectF(at, QSizeF(needs, high)));
        at.rx() += needs;
    }
    for (auto& [trace, box] : entries) {
        box.translate(0.0, top_ - at.y() - high);
    }
    return entries;
}

std::optional<std::size_t>
ModelFigure::legendAt(QPointF at, double wide, const QFont& font) const
{
    for (const auto& [trace, box] : legend(wide, font)) {
        if (box.contains(at)) {
            return trace;
        }
    }
    return {};
}

void
ModelFigure::paintHead(QPainter& painter, double wide) const
{
    if (!title_.isEmpty()) {
        QFont font = painter.font();
        font.setPixelSize(titleSize_);
        Words words(title_, font, ink_);
        words.paint(painter, { 0.05 * wide, 2.0 * kGapWords });
    }
    for (const auto& [k, box] : legend(wide, painter.font())) {
        const ModelTrace& trace = traces_[k];
        painter.setOpacity(trace.hidden ? 0.4 : 1.0);
        const QPointF middle(box.left() + 0.5 * kSwatch, box.center().y());
        if (trace.lines) {
            painter.setPen(QPen(trace.colour, 2.0, trace.dashed ? Qt::DashLine : Qt::SolidLine, Qt::FlatCap));
            painter.drawLine(middle - QPointF(0.5 * kSwatch, 0.0), middle + QPointF(0.5 * kSwatch, 0.0));
        }
        if (!trace.triangles.empty()) {
            QColor colour = trace.colour;
            colour.setAlphaF(static_cast<float>(std::max(0.3, trace.opacity)));
            painter.fillRect(QRectF(middle - QPointF(6.0, 6.0), QSizeF(12.0, 12.0)), colour);
        }
        if (trace.markers) {
            constexpr double kHalf = 4.5; // [px]
            painter.setPen(trace.dot == Dot::Ring || trace.dot == Dot::Cross ? QPen(trace.markerColour, 2.0)
                                                                             : QPen(Qt::NoPen));
            painter.setBrush(trace.dot == Dot::Ring ? QBrush(Qt::NoBrush) : QBrush(trace.markerColour));
            if (trace.dot == Dot::Diamond) {
                const std::array<QPointF, 4> corners{ middle - QPointF(kHalf, 0.0),
                                                      middle - QPointF(0.0, kHalf),
                                                      middle + QPointF(kHalf, 0.0),
                                                      middle + QPointF(0.0, kHalf) };
                painter.drawPolygon(corners.data(), static_cast<int>(corners.size()));
            } else if (trace.dot == Dot::Cross) {
                painter.drawLine(middle - QPointF(kHalf, 0.0), middle + QPointF(kHalf, 0.0));
                painter.drawLine(middle - QPointF(0.0, kHalf), middle + QPointF(0.0, kHalf));
            } else {
                painter.drawEllipse(
                    middle, trace.dot == Dot::Ring ? kHalf - 1.0 : kHalf, trace.dot == Dot::Ring ? kHalf - 1.0 : kHalf);
            }
        }
        painter.setPen(muted_);
        painter.drawText(
            box.adjusted(kSwatch + kGapWords, 0.0, 0.0, 0.0), Qt::AlignLeft | Qt::AlignVCenter, trace.name);
    }
    painter.setOpacity(1.0);
}

void
ModelFigure::paintAxes(QPainter& painter, QSizeF size, const Camera& camera) const
{
    const Vec3 low = inView(low_), high = inView(high_);
    const auto behind = farSides(camera);
    const std::optional<QPointF> middle = project({}, size, camera);
    if (!middle) {
        return;
    }
    painter.setPen(muted_);
    const QFontMetricsF metrics(painter.font());
    for (std::size_t a = 0; a < 3; ++a) {
        // Of the box's four edges along this axis, two are on its outline; the lower one, or for z the left one.
        const std::size_t b = (a + 1) % 3, c = (a + 2) % 3;
        std::optional<std::pair<Vec3, Vec3>> edge;
        QPointF place;
        for (const bool first : { true, false }) {
            Vec3 from = low;
            part(from, b) = part((behind[b] == 0) == first ? low : high, b);
            part(from, c) = part((behind[c] == 0) != first ? low : high, c);
            Vec3 to = from;
            part(to, a) = part(high, a);
            const std::optional<QPointF> at = project((from + to) * 0.5, size, camera);
            if (at && (!edge || (a == 2 ? at->x() < place.x() : at->y() > place.y()))) {
                edge = { from, to };
                place = *at;
            }
        }
        const std::optional<QPointF> start = edge ? project(edge->first, size, camera) : std::nullopt;
        const std::optional<QPointF> end = edge ? project(edge->second, size, camera) : std::nullopt;
        if (!start || !end) {
            continue;
        }
        const double shown = lengthOf(*end - *start);
        if (shown < kLeastAxis) {
            continue;
        }
        QPointF out((end->y() - start->y()) / shown, (start->x() - end->x()) / shown); // across the edge, outwards
        if (QPointF::dotProduct(out, place - *middle) < 0.0) {
            out = -out;
        }
        const ModelAxis& axis = axes_[a];
        const double room = axis.marks.size() > 1 ? shown / static_cast<double>(axis.marks.size()) : shown;
        const auto every = static_cast<std::size_t>(std::ceil(kMarkRoom / room));
        double taken = 0.0; // [px] by the numbers, across the edge
        for (std::size_t k = 0; k < axis.marks.size(); k += every) {
            Vec3 at = edge->first;
            part(at, a) = axis.marks[k].first;
            if (const std::optional<QPointF> where = project(at, size, camera)) {
                const QSizeF box = metrics.size(0, axis.marks[k].second);
                const double half = 0.5 * (std::abs(out.x()) * box.width() + std::abs(out.y()) * box.height());
                const QPointF middleOf = *where + out * (kWordsAway + half);
                painter.drawText(QRectF(middleOf - QPointF(box.width() / 2.0, box.height() / 2.0), box),
                                 Qt::AlignCenter,
                                 axis.marks[k].second);
                taken = std::max(taken, 2.0 * half);
            }
        }
        // The title runs along the edge, read from the left or from below; one that is longer stands beside it.
        const QSizeF line = metrics.size(0, axis.title);
        painter.save();
        if (line.width() <= shown) {
            double turned = std::atan2(end->y() - start->y(), end->x() - start->x()) * 180.0 / std::numbers::pi;
            turned -= turned > 60.0 ? 180.0 : turned <= -120.0 ? -180.0 : 0.0;
            painter.translate(place + out * (2.0 * kWordsAway + taken + 0.5 * line.height()));
            painter.rotate(turned);
            painter.drawText(
                QRectF(QPointF(-0.5 * line.width(), -0.5 * line.height()), line), Qt::AlignCenter, axis.title);
        } else {
            constexpr int kHow = Qt::AlignCenter | Qt::TextWordWrap;
            const QSizeF box =
                metrics.boundingRect(QRectF(0.0, 0.0, kTitleWide, size.height()), kHow, axis.title).size();
            const double half = 0.5 * (std::abs(out.x()) * box.width() + std::abs(out.y()) * box.height());
            const QPointF middleOf = place + out * (2.0 * kWordsAway + taken + half);
            painter.drawText(QRectF(middleOf - QPointF(0.5 * box.width(), 0.5 * box.height()), box), kHow, axis.title);
        }
        painter.restore();
    }
}

void
ModelFigure::paintNotes(QPainter& painter, QSizeF size, const Camera& camera) const
{
    for (const ModelNote& note : notes_) {
        const std::optional<QPointF> at = project(note.at, size, camera);
        if (!at) {
            continue;
        }
        constexpr double kInner = 5.0; // [px] between the border and the words
        Words words(note.text, painter.font(), ink_);
        QRectF box(QPointF(), words.size() + QSizeF(2.0 * kInner, 2.0 * kInner));
        box.moveCenter(*at + note.offset);
        painter.setPen(QPen(note.border, 1.0));
        painter.setBrush(raised_);
        painter.drawLine(*at, box.center());
        painter.drawRect(box);
        words.paint(painter, box.topLeft() + QPointF(kInner, kInner));
    }
}

void
ModelFigure::paintBar(QPainter& painter, QSizeF size) const
{
    const QFontMetricsF metrics(painter.font());
    double wide = metrics.horizontalAdvance(bar_->title);
    for (const auto& [at, text] : bar_->marks) {
        wide = std::max(wide, metrics.horizontalAdvance(text));
    }
    constexpr double kOff = 10.0, kMark = 5.0; // [px]
    const double high = bar_->length * size.height() - metrics.height() - 2.0 * kOff;
    const double left = bar_->left ? kOff : size.width() - wide - kBarWidth - 2.0 * kMark - kOff;
    const QRectF bar(left, 0.5 * (size.height() - high) + 0.5 * metrics.height(), kBarWidth, high);
    QLinearGradient colours(bar.bottomLeft(), bar.topLeft());
    // Two stops at one place are a step, which a gradient keeps only when they are not quite at the same place.
    double before = -1.0;
    for (const auto& [at, colour] : bar_->stops) {
        before = at > before ? at : std::min(1.0, before + 1.0e-6);
        colours.setColorAt(before, colour);
    }
    painter.setPen(QPen(muted_, 1.0));
    painter.setBrush(colours);
    painter.drawRect(bar);
    painter.setPen(muted_);
    painter.drawText(QPointF(bar.left(), bar.top() - metrics.descent() - kMark), bar_->title);
    double last = std::numeric_limits<double>::infinity(); // a number that would lie on the one below it is left out
    for (const auto& [at, text] : bar_->marks) {
        const double y = bar.bottom() - at * high;
        painter.drawLine(QPointF(bar.right(), y), QPointF(bar.right() + kMark, y));
        if (last - y >= 0.9 * metrics.height()) {
            painter.drawText(QPointF(bar.right() + 1.5 * kMark, y + 0.5 * (metrics.ascent() - metrics.descent())),
                             text);
            last = y;
        }
    }
}

void
ModelFigure::paintWords(QPainter& painter, QSizeF size, const Camera& camera) const
{
    painter.save();
    painter.setClipRect(QRectF(QPointF(), size));
    if (!axes_.empty()) {
        paintAxes(painter, size, camera);
    }
    const QFontMetricsF metrics(painter.font());
    for (const ModelTrace& trace : traces_) {
        for (std::size_t k = 0; trace.words && !trace.hidden && k < trace.count(); ++k) {
            const QString text = trace.textOf(k);
            const std::optional<QPointF> at = project(trace.point(k), size, camera);
            if (text.isEmpty() || !at) {
                continue;
            }
            const double wide = metrics.horizontalAdvance(text), off = trace.markers ? 0.5 * trace.size(k) + 2.0 : 2.0;
            painter.setPen(trace.ink);
            painter.drawText(trace.wordsBelow ? *at + QPointF(-wide - off, metrics.ascent() + off)
                                              : *at - QPointF(wide / 2.0, metrics.descent() + off),
                             text);
        }
    }
    paintNotes(painter, size, camera);
    if (bar_) {
        paintBar(painter, size);
    }
    painter.restore();
    if (!caption_.isEmpty()) {
        painter.setPen(muted_);
        painter.drawText(QRectF(0.0, size.height(), size.width(), bottom_), Qt::AlignLeft | Qt::AlignVCenter, caption_);
    }
}

void
ModelFigure::paintHover(QPainter& painter, QSizeF size, QPointF pointer, const QString& text) const
{
    constexpr double kInner = 6.0, kOff = 14.0; // [px]
    Words words(text, painter.font(), ink_);
    QRectF box(pointer + QPointF(kOff, -0.5 * words.size().height()),
               words.size() + QSizeF(2.0 * kInner, 2.0 * kInner));
    if (box.right() > size.width()) {
        box.moveRight(pointer.x() - kOff);
    }
    box.moveTop(std::clamp(box.top(), 0.0, std::max(0.0, size.height() - box.height())));
    painter.setPen(QPen(border_, 1.0));
    painter.setBrush(raised_);
    painter.drawRoundedRect(box, 4.0, 4.0);
    words.paint(painter, box.topLeft() + QPointF(kInner, kInner));
}

QJsonObject
ModelFigure::state() const
{
    QJsonArray names, legend, hidden;
    for (const ModelTrace& trace : traces_) {
        names << trace.name;
        if (trace.inLegend) {
            legend << trace.name;
        }
        if (trace.hidden) {
            hidden << trace.name;
        }
    }
    const auto list = [](const Vec3& v) { return QJsonArray{ v.x, v.y, v.z }; };
    return { { QStringLiteral("traces"), names },
             { QStringLiteral("legend"), legend },
             { QStringLiteral("hidden"), hidden },
             { QStringLiteral("title"), title_ },
             { QStringLiteral("notes"), static_cast<int>(notes_.size()) },
             { QStringLiteral("centre"), list(centre_) },
             { QStringLiteral("scale"), scale_ },
             { QStringLiteral("revision"), revision_ } };
}

} // namespace sms
