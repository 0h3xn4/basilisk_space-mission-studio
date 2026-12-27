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

#include "figure_view.h"

#include "decimation.h"

#include <QAbstractButton>
#include <QFontMetricsF>
#include <QLineF>
#include <QList>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>

#include <algorithm>
#include <cmath>

namespace sms {

namespace {

constexpr double kGap = 8.0;            // [px]
constexpr double kLeastDrag = 6.0;      // [px] a shorter drag is a click
constexpr double kStraightDrag = 24.0;  // [px] a drag flatter than this zooms one axis only
constexpr double kSwatch = 22.0;        // [px] a legend entry's line
constexpr double kReach = 20.0;         // [px] from the pointer to the point it names
constexpr std::size_t kCrowd = 10000;   // points of one trace
constexpr int kButton = 22;             // [px]
constexpr double kButtonStroke = 1.4;   // [px]

QFont
sized(const QFont& base, double pixels, bool strong = false)
{
    QFont font(base);
    font.setPixelSize(std::max(1, static_cast<int>(std::lround(pixels))));
    if (strong) {
        font.setWeight(QFont::DemiBold);
    }
    return font;
}

struct Scales
{
    QRectF area;
    Shown shown;

    double x(double value) const
    {
        return area.left() + (value - shown.x.first) / (shown.x.second - shown.x.first) * area.width();
    }
    double y(double value) const
    {
        return area.bottom() - (value - shown.y.first) / (shown.y.second - shown.y.first) * area.height();
    }
    double xAt(double px) const
    {
        return shown.x.first + (px - area.left()) / area.width() * (shown.x.second - shown.x.first);
    }
    double yAt(double px) const
    {
        return shown.y.first + (area.bottom() - px) / area.height() * (shown.y.second - shown.y.first);
    }
};

/// The part of a drag inside the plot: a rectangle that may have no height or no width, which QRectF's own `&` loses.
QRectF
boxOf(QPointF from, QPointF to, const QRectF& area)
{
    const auto inside = [&area](QPointF at) {
        return QPointF(std::clamp(at.x(), area.left(), area.right()), std::clamp(at.y(), area.top(), area.bottom()));
    };
    return QRectF(inside(from), inside(to)).normalized();
}

struct LegendEntry
{
    std::size_t trace;
    QRectF box;
};

int
valueMarks(const Axis& axis, double height, const QFontMetricsF& metrics)
{
    return axis.kind == Axis::Kind::Names ? 1 : std::max(2, static_cast<int>(height / (3.2 * metrics.height())));
}

/// The entries around the plot's `area`; before that is known, only how many rows they take.
std::vector<LegendEntry>
legendEntries(const Figure& figure, const QRectF& area, const QSizeF& size, const QFont& base, int* rowCount = nullptr)
{
    std::vector<LegendEntry> entries;
    if (!figure.legend) {
        return entries;
    }
    const QFontMetricsF metrics(sized(base, figure.x.textSize));
    const double height = metrics.height() + 4.0;
    double widest = 0.0;
    for (std::size_t k = 0; k < figure.traces.size(); ++k) {
        if (figure.traces[k].inLegend) {
            const double wide = kSwatch + kGap + metrics.horizontalAdvance(figure.traces[k].name) + 1.5 * kGap;
            entries.push_back({k, {0.0, 0.0, wide, height}});
            widest = std::max(widest, wide);
        }
    }
    if (figure.legendPlace == Figure::LegendPlace::Right) {
        double top = area.top();
        for (LegendEntry& entry : entries) {
            entry.box.moveTo(area.right() + kGap, top);
            top += height;
        }
        return entries;
    }
    // Rows of entries as wide as the plot; above it they end at its right edge and grow upwards.
    std::vector<std::vector<LegendEntry*>> rows(1);
    double used = 0.0;
    for (LegendEntry& entry : entries) {
        if (used > 0.0 && used + entry.box.width() > area.width()) {
            rows.emplace_back();
            used = 0.0;
        }
        rows.back().push_back(&entry);
        used += entry.box.width();
    }
    if (rowCount != nullptr) {
        *rowCount = static_cast<int>(rows.size());
    }
    const bool above = figure.legendPlace == Figure::LegendPlace::Above;
    double top = above ? area.top() - 4.0 - static_cast<double>(rows.size()) * height
                       : area.bottom() + 0.18 * area.height();
    top = above ? top : std::min(top, size.height() - static_cast<double>(rows.size()) * height);
    for (const auto& row : rows) {
        double wide = 0.0;
        for (const LegendEntry* entry : row) {
            wide += entry->box.width();
        }
        double left = above ? area.right() - wide : area.left();
        for (LegendEntry* entry : row) {
            entry->box.moveTo(left, top);
            left += entry->box.width();
        }
        top += height;
    }
    return entries;
}

QPen
penOf(const Trace& trace)
{
    QPen pen(trace.colour, trace.width, trace.dash, Qt::FlatCap, Qt::BevelJoin);
    if (trace.dash == Qt::DashLine) {
        pen.setDashPattern({6.0 / std::max(trace.width, 1.0) * 1.5, 6.0 / std::max(trace.width, 1.0) * 1.5});
    }
    return pen;
}

/// The stretch of a rising trace that is in view, with one point on each side so that the line reaches the edges.
std::pair<std::size_t, std::size_t>
inView(const Trace& trace, Range x)
{
    if (!trace.rising) {
        return {0, trace.x.size()};
    }
    const auto from = std::lower_bound(trace.x.begin(), trace.x.end(), x.first) - trace.x.begin();
    const auto to = std::upper_bound(trace.x.begin(), trace.x.end(), x.second) - trace.x.begin();
    return {static_cast<std::size_t>(std::max<std::ptrdiff_t>(from - 1, 0)),
            std::min(static_cast<std::size_t>(to) + 1, trace.x.size())};
}

void
drawLine(QPainter& painter, const Trace& trace, const Scales& scales, double scale)
{
    const auto [first, last] = inView(trace, scales.shown.x);
    if (last <= first) {
        return;
    }
    std::vector<std::int64_t> keep;
    if (trace.rising) {
        keep = displayIndices({trace.y.data() + first, last - first},
                              2 * static_cast<std::size_t>(scales.area.width() * scale) + 2);
    } else {
        keep.resize(last - first);
        for (std::size_t k = 0; k < keep.size(); ++k) {
            keep[k] = static_cast<std::int64_t>(k);
        }
    }
    // Far outside the plot a coordinate is held at its edge: a pixel number of 1e12 stalls the painter.
    const double farX = 4.0 * scales.area.width() + 1.0e4;
    const double farY = 4.0 * scales.area.height() + 1.0e4;
    const auto place = [&](std::size_t k) {
        return QPointF(std::clamp(scales.x(trace.x[k]), -farX, farX), std::clamp(scales.y(trace.y[k]), -farY, farY));
    };
    QList<QLineF> pieces;
    QPainterPath dashed; // dashes run on along the whole line, over its points
    const bool solid = trace.dash == Qt::SolidLine;
    QPointF before;
    bool joined = false;
    for (const std::int64_t kept : keep) {
        const std::size_t k = first + static_cast<std::size_t>(kept);
        if (!std::isfinite(trace.x[k]) || !std::isfinite(trace.y[k])) {
            joined = false;
            continue;
        }
        const QPointF here = place(k);
        if (joined && trace.steps) {
            const QPointF corner(here.x(), before.y());
            solid ? static_cast<void>(pieces << QLineF(before, corner) << QLineF(corner, here))
                  : (dashed.lineTo(corner), dashed.lineTo(here));
        } else if (joined) {
            solid ? static_cast<void>(pieces << QLineF(before, here)) : dashed.lineTo(here);
        } else if (!solid) {
            dashed.moveTo(here);
        }
        before = here;
        joined = true;
    }
    QPen pen = penOf(trace);
    if (solid) { // piece by piece: Qt strokes a dense polyline wider than a pixel 250 times slower (TimePlot)
        pen.setCapStyle(trace.width < 5.0 ? Qt::RoundCap : Qt::FlatCap);
        painter.setPen(pen);
        painter.drawLines(pieces);
    } else {
        painter.setPen(pen);
        painter.setBrush(Qt::NoBrush);
        painter.drawPath(dashed);
    }
}

void
drawMarkers(QPainter& painter, const Trace& trace, const Scales& scales, double scale)
{
    const auto [first, last] = inView(trace, scales.shown.x);
    const double half = 0.5 * trace.markerSize;
    if (half <= 0.0) {
        return;
    }
    const QRectF reach = scales.area.adjusted(-half, -half, half, half);
    // Of a crowd only the first dot on each pixel is drawn: the others would lie under it.
    const auto across = static_cast<std::size_t>(reach.width()) + 2;
    std::vector<bool> taken(last - first > kCrowd ? across * (static_cast<std::size_t>(reach.height()) + 2) : 0);
    // And it is a stamp of one dot, set on whole pixels: many times faster than a new circle.
    QPixmap stamp;
    if (!taken.empty() && !trace.ticks) {
        stamp = QPixmap(QSize(1, 1) * std::ceil((trace.markerSize + 2.0) * scale));
        stamp.setDevicePixelRatio(scale);
        stamp.fill(Qt::transparent);
        QPainter dot(&stamp);
        dot.setRenderHint(QPainter::Antialiasing);
        dot.setPen(Qt::NoPen);
        dot.setBrush(trace.markerColour);
        dot.drawEllipse(QPointF(half + 1.0, half + 1.0), half, half);
    }
    QList<QLineF> strokes;
    painter.setPen(Qt::NoPen);
    painter.setBrush(trace.markerColour);
    for (std::size_t k = first; k < last; ++k) {
        const QPointF at(scales.x(trace.x[k]), scales.y(trace.y[k]));
        if (!reach.contains(at)) { // a gap (NaN) is in no rectangle
            continue;
        }
        if (!taken.empty()) {
            const std::size_t pixel = static_cast<std::size_t>(at.y() - reach.top()) * across +
                                      static_cast<std::size_t>(at.x() - reach.left());
            if (taken[pixel]) {
                continue;
            }
            taken[pixel] = true;
        }
        if (trace.ticks) {
            strokes << QLineF(at.x(), at.y() - half, at.x(), at.y() + half);
        } else if (!stamp.isNull()) {
            painter.drawPixmap(QPointF(std::round((at.x() - half - 1.0) * scale) / scale,
                                       std::round((at.y() - half - 1.0) * scale) / scale),
                               stamp);
        } else {
            painter.drawEllipse(at, half, half);
        }
    }
    painter.setPen(QPen(trace.markerColour, 1.0));
    painter.drawLines(strokes);
}

void
drawAxes(QPainter& painter, const Figure& figure, const Scales& scales, const QFont& base)
{
    const QRectF& area = scales.area;
    const auto draw = [&](const Axis& axis, bool ofX) {
        if (!axis.visible) {
            return;
        }
        const QFont font = sized(base, axis.textSize);
        const QFontMetricsF metrics(font);
        painter.setFont(font);
        const bool dates = axis.kind == Axis::Kind::Date;
        const double apart = dates ? 100.0 : 90.0; // [px] between two marks of the time axis
        const int wanted = ofX ? std::max(2, static_cast<int>(area.width() / apart)) : valueMarks(axis, area.height(), metrics);
        const Range range = ofX ? scales.shown.x : scales.shown.y;
        double taken = -1.0e9;
        for (const AxisMark& mark : marksOf(axis, range, wanted)) {
            const double at = ofX ? scales.x(mark.at) : scales.y(mark.at);
            const bool zero = axis.kind == Axis::Kind::Number && mark.at == 0.0;
            painter.setPen(QPen(zero ? axis.zero : axis.grid, 1.0));
            painter.drawLine(ofX ? QLineF(at, area.top(), at, area.bottom()) : QLineF(area.left(), at, area.right(), at));
            painter.setPen(axis.text);
            if (!ofX) {
                const double wide = std::max(area.left() - 5.0, 1.0);
                const QString text = metrics.elidedText(mark.text, Qt::ElideLeft, wide);
                painter.drawText(QRectF(0.0, at - metrics.height() / 2, wide, metrics.height()),
                                 Qt::AlignRight | Qt::AlignVCenter, text);
                continue;
            }
            const double half = 0.5 * metrics.boundingRect(QRectF(0, 0, 1e4, 1e4), 0, mark.text).width() + 2.0;
            if (at - half < taken) { // two texts would touch
                continue;
            }
            taken = at + half;
            painter.drawText(QRectF(at - half, area.bottom() + 4.0, 2.0 * half, 2.0 * metrics.height()),
                             Qt::AlignHCenter | Qt::AlignTop, mark.text);
        }
        if (axis.title.isEmpty()) {
            return;
        }
        painter.setPen(axis.text);
        if (ofX) {
            const double top = area.bottom() + 4.0 + (dates ? 2.0 : 1.0) * metrics.height() + 4.0;
            painter.drawText(QRectF(area.left(), top, area.width(), metrics.height()), Qt::AlignCenter, axis.title);
        } else {
            painter.save();
            painter.translate(metrics.height() / 2 + 3.0, area.center().y());
            painter.rotate(-90.0);
            painter.drawText(QRectF(-0.5 * area.height() - 40.0, -metrics.height() / 2, area.height() + 80.0,
                                    metrics.height()),
                             Qt::AlignCenter, axis.title);
            painter.restore();
        }
    };
    draw(figure.x, true);
    draw(figure.y, false);
}

/// The signs of the buttons over a plot, drawn in a square of 16 x 16.
void
drawSign(QPainter& painter, int kind, const QColor& colour)
{
    painter.setPen(QPen(colour, kButtonStroke, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    const auto line = [&](double a, double b, double c, double d) { painter.drawLine(QLineF(a, b, c, d)); };
    switch (kind) {
        case 0: // pan: four arrows
            line(8, 2, 8, 14);
            line(2, 8, 14, 8);
            for (const auto& [x, y, dx, dy] : {std::array{8.0, 2.0, 2.0, 2.0}, std::array{8.0, 14.0, 2.0, -2.0}}) {
                line(x, y, x - dx, y + dy);
                line(x, y, x + dx, y + dy);
                line(y, x, y + dy, x - dx);
                line(y, x, y + dy, x + dx);
            }
            break;
        case 1: // zoom in
        case 2: // zoom out
            painter.drawEllipse(QPointF(7, 7), 4.8, 4.8);
            line(10.6, 10.6, 14, 14);
            line(5, 7, 9, 7);
            if (kind == 1) {
                line(7, 5, 7, 9);
            }
            break;
        case 3: // all of it: four corners
            for (const auto& [x, y] : {std::pair{2.5, 2.5}, std::pair{13.5, 2.5}, std::pair{2.5, 13.5}, std::pair{13.5, 13.5}}) {
                line(x, y, x + (x < 8 ? 3.5 : -3.5), y);
                line(x, y, x, y + (y < 8 ? 3.5 : -3.5));
            }
            break;
        default: // a calculator
            painter.drawRoundedRect(QRectF(3.0, 1.5, 10.0, 13.0), 1.5, 1.5);
            line(5.5, 4.5, 10.5, 4.5);
            for (const double y : {8.0, 11.5}) {
                for (const double x : {5.6, 8.0, 10.4}) {
                    painter.drawPoint(QPointF(x, y));
                }
            }
    }
}

/// A button over the plot. Drawn here: a tool button would take the app's style sheet, made for its forms.
class PlotButton : public QAbstractButton
{
  public:
    PlotButton(int kind, const FigureView* view, QWidget* parent)
      : QAbstractButton(parent)
      , kind_(kind)
      , view_(view)
    {
        setFixedSize(kButton, kButton);
        setFocusPolicy(Qt::NoFocus);
        setCursor(Qt::ArrowCursor);
    }

  protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter painter(this);
        painter.setRenderHint(QPainter::Antialiasing);
        const Figure& figure = view_->figure();
        painter.fillRect(rect(), figure.hoverBack);
        if (underMouse() || isChecked()) {
            QColor behind = figure.x.text;
            behind.setAlphaF(0.2F);
            painter.setPen(Qt::NoPen);
            painter.setBrush(behind);
            painter.drawRoundedRect(rect(), 4.0, 4.0);
            painter.setBrush(Qt::NoBrush);
        }
        painter.translate(0.5 * (kButton - 16), 0.5 * (kButton - 16));
        drawSign(painter, kind_, figure.x.text);
    }
    void enterEvent(QEnterEvent*) override { update(); }
    void leaveEvent(QEvent*) override { update(); }

  private:
    int kind_;
    const FigureView* view_;
};

} // namespace

QRectF
plotArea(const Figure& figure, const Shown& shown, const QSizeF& size, const QFont& font)
{
    QMarginsF m = figure.margin;
    const QFontMetricsF metrics(sized(font, figure.y.textSize));
    if (figure.y.visible) {
        double widest = 0.0;
        const int wanted = valueMarks(figure.y, size.height() - m.top() - m.bottom(), metrics);
        for (const AxisMark& mark : marksOf(figure.y, shown.y, wanted)) {
            widest = std::max(widest, metrics.horizontalAdvance(mark.text));
        }
        const double title = figure.y.title.isEmpty() ? 0.0 : metrics.height() + 10.0;
        m.setLeft(std::max(m.left(), std::min(widest + title + 7.0, 0.45 * size.width())));
    }
    if (figure.legend && figure.legendPlace == Figure::LegendPlace::Above) {
        const QRectF wide(m.left(), 0.0, std::max(1.0, size.width() - m.left() - m.right()), 1.0);
        int rows = 0;
        double legend = 0.0;
        for (const LegendEntry& entry : legendEntries(figure, wide, size, font, &rows)) {
            legend += entry.box.width();
        }
        const double height = rows * (metrics.height() + 4.0) + 4.0;
        const QFontMetricsF title(sized(font, figure.titleSize));
        // Beside the title when both fit in the width, else under it.
        const bool beside = rows == 1 && 0.05 * size.width() + title.horizontalAdvance(figure.title) + legend + 2.0 * kGap <
                                           size.width() - m.right();
        const double heading = title.height() + (figure.subtitle.isEmpty() ? 0.0 : metrics.height()) + 4.0;
        m.setTop(std::max(m.top(), beside ? height + kButton : heading + height));
    } else if (figure.legend && figure.legendPlace == Figure::LegendPlace::Right) {
        double widest = 0.0;
        for (const LegendEntry& entry : legendEntries(figure, {}, size, font)) {
            widest = std::max(widest, entry.box.width());
        }
        m.setRight(std::max(m.right(), std::min(widest + kGap, 0.4 * size.width())));
    }
    return {m.left(), m.top(), std::max(1.0, size.width() - m.left() - m.right()),
            std::max(1.0, size.height() - m.top() - m.bottom())};
}

void
drawFigure(QPainter& painter, const Figure& figure, const Shown& shown, const QSizeF& size, double scale)
{
    const QFont base = painter.font();
    const Scales scales{plotArea(figure, shown, size, base), shown};
    painter.save();
    painter.setRenderHint(QPainter::Antialiasing);

    // The title, in the middle of the top margin, over the legend's row when both are there.
    const QFont titleFont = sized(base, figure.titleSize);
    const QFont subtitleFont = sized(base, figure.x.textSize);
    const double titleHeight = QFontMetricsF(titleFont).height();
    const double subtitleHeight = figure.subtitle.isEmpty() ? 0.0 : QFontMetricsF(subtitleFont).height();
    const double left = 0.05 * size.width();
    double top = std::max(2.0, 0.5 * (figure.margin.top() - titleHeight - subtitleHeight));
    painter.setFont(titleFont);
    painter.setPen(figure.titleColour);
    const double wide = size.width() - left - kGap;
    painter.drawText(QRectF(left, top, wide, titleHeight), Qt::AlignLeft,
                     QFontMetricsF(titleFont).elidedText(figure.title, Qt::ElideRight, wide));
    painter.setFont(subtitleFont);
    painter.setPen(figure.subtitleColour);
    painter.drawText(QRectF(left, top + titleHeight, wide, subtitleHeight), Qt::AlignLeft, figure.subtitle);
    if (!figure.note.isEmpty()) {
        painter.drawText(QRectF({0.0, 0.0}, size), Qt::AlignCenter | Qt::TextWordWrap, figure.note);
    }

    const QRectF& area = scales.area;
    painter.save();
    painter.setClipRect(area);
    for (const Mark& mark : figure.marks) { // under the grid
        const double from = std::clamp(scales.x(mark.from), area.left() - 10.0, area.right() + 10.0);
        const double to = std::clamp(scales.x(mark.to), area.left() - 10.0, area.right() + 10.0);
        painter.setOpacity(mark.opacity);
        if (mark.band) {
            painter.fillRect(QRectF(from, area.top(), to - from, area.height()), mark.colour);
        } else {
            painter.setPen(QPen(mark.colour, mark.width, mark.dash));
            painter.drawLine(QLineF(from, area.top(), from, area.bottom()));
        }
    }
    painter.restore();

    drawAxes(painter, figure, scales, base);

    painter.save();
    painter.setClipRect(area);
    for (const Trace& trace : figure.traces) {
        if (!trace.visible || trace.x.empty()) {
            continue;
        }
        painter.setOpacity(trace.opacity);
        if (trace.lines) {
            drawLine(painter, trace, scales, scale);
        }
        if (trace.markers) {
            drawMarkers(painter, trace, scales, scale);
        }
    }
    painter.restore();

    painter.setFont(sized(base, figure.x.textSize));
    for (const LegendEntry& entry : legendEntries(figure, area, size, base)) {
        const Trace& trace = figure.traces[entry.trace];
        const double middle = entry.box.center().y();
        painter.setOpacity(trace.visible ? 1.0 : 0.4);
        if (trace.lines) {
            QPen pen = penOf(trace);
            pen.setWidthF(std::min(trace.width, 4.0));
            painter.setPen(pen);
            painter.drawLine(QLineF(entry.box.left(), middle, entry.box.left() + kSwatch, middle));
        } else {
            painter.setPen(Qt::NoPen);
            painter.setBrush(trace.markerColour);
            painter.drawEllipse(QPointF(entry.box.left() + 0.5 * kSwatch, middle), 3.0, 3.0);
        }
        painter.setPen(figure.x.text);
        painter.drawText(entry.box.adjusted(kSwatch + kGap - 2.0, 0.0, kGap, 0.0), Qt::AlignLeft | Qt::AlignVCenter, trace.name);
    }
    painter.restore();
}

FigureView::FigureView(QWidget* parent)
  : QWidget(parent)
{
    setObjectName(QStringLiteral("FigureView"));
    setMouseTracking(true);
    const std::array<QString, 5> tips{tr("Pan"), tr("Zoom in"), tr("Zoom out"), tr("Show all"),
                                      tr("How was this series made?")};
    for (std::size_t k = 0; k < tips.size(); ++k) {
        auto* button = new PlotButton(static_cast<int>(k), this, this);
        button->setToolTip(tips[k]);
        button->setAccessibleName(tips[k]);
        button->hide();
        buttons_.push_back(button);
    }
    buttons_[0]->setCheckable(true);
    connect(buttons_[0], &QAbstractButton::toggled, this, [this](bool on) {
        panning_ = on;
        unsetCursor();
    });
    connect(buttons_[1], &QAbstractButton::clicked, this, [this] { zoomBy(0.5); });
    connect(buttons_[2], &QAbstractButton::clicked, this, [this] { zoomBy(2.0); });
    connect(buttons_[3], &QAbstractButton::clicked, this, [this] { setRanges({}, {}); });
    connect(buttons_[4], &QAbstractButton::clicked, this, &FigureView::lineageAsked);
}

void
FigureView::setFigure(Figure figure)
{
    // A trace hidden in the legend stays hidden when a run sends more samples; so does the zoom.
    for (Trace& trace : figure.traces) {
        for (const Trace& old : figure_.traces) {
            if (old.name == trace.name && !old.visible) {
                trace.visible = false;
            }
        }
    }
    const bool other = figure.x.kind != figure_.x.kind || figure.x.title != figure_.x.title ||
                       figure.title != figure_.title;
    if (other) {
        x_.reset();
        y_.reset();
    }
    figure_ = std::move(figure);
    pointed_.clear();
    setAccessibleName(figure_.title);
    redraw();
}

Shown
FigureView::shown() const
{
    const Range x = x_ ? *x_ : figure_.x.fixed ? figure_.x.range : autoRange(figure_, true);
    const Range y = y_ ? *y_ : figure_.y.fixed ? figure_.y.range : autoRange(figure_, false);
    return {x, y};
}

void
FigureView::redraw()
{
    drawn_ = {};
    update();
}

void
FigureView::showX(std::optional<Range> range)
{
    x_ = range;
    redraw();
}

void
FigureView::showAll()
{
    x_.reset();
    y_.reset();
    redraw();
}

void
FigureView::setCursorAt(double x)
{
    cursor_ = x;
    update();
}

void
FigureView::setCursorColour(const QColor& colour)
{
    cursorColour_ = colour;
    update();
}

void
FigureView::setLineageShown(bool shown)
{
    lineage_ = shown;
}

void
FigureView::setFocusFrame(const QColor& colour)
{
    if (frame_ != colour) {
        frame_ = colour;
        update();
    }
}

void
FigureView::setRanges(std::optional<Range> x, std::optional<Range> y)
{
    for (const auto& range : {x, y}) {
        if (range && !(range->second - range->first > 1.0e-12 * std::max(1.0e-3, std::abs(range->first)))) {
            return; // nothing more to see there
        }
    }
    const bool moved = x != x_;
    x_ = x;
    y_ = y;
    redraw();
    if (moved) {
        emit xZoomed(x_);
    }
}

void
FigureView::zoomBy(double factor)
{
    const auto wider = [factor](Range range) {
        const double middle = 0.5 * (range.first + range.second);
        const double half = 0.5 * factor * (range.second - range.first);
        return Range{middle - half, middle + half};
    };
    const Shown now = shown();
    setRanges(wider(now.x), wider(now.y));
}

void
FigureView::paintEvent(QPaintEvent*)
{
    const double ratio = devicePixelRatioF();
    if (drawn_.isNull()) {
        drawn_ = QPixmap(size() * ratio);
        drawn_.setDevicePixelRatio(ratio);
        drawn_.fill(Qt::transparent);
        QPainter painter(&drawn_);
        painter.setFont(font());
        drawFigure(painter, figure_, shown(), size(), ratio);
    }
    QPainter painter(this);
    painter.drawPixmap(0, 0, drawn_);
    painter.setRenderHint(QPainter::Antialiasing);
    const Shown now = shown();
    const Scales scales{plotArea(figure_, now, size(), font()), now};
    if (std::isfinite(cursor_) && cursor_ >= scales.shown.x.first && cursor_ <= scales.shown.x.second) {
        painter.setPen(QPen(cursorColour_, 2.0));
        painter.drawLine(QLineF(scales.x(cursor_), scales.area.top(), scales.x(cursor_), scales.area.bottom()));
    }
    if (dragging_ && pressed_ && !panning_) {
        QRectF box = boxOf(*pressed_, pointer_, scales.area);
        if (box.height() < kStraightDrag && box.width() > box.height()) {
            box = {box.left(), scales.area.top(), box.width(), scales.area.height()};
        } else if (box.width() < kStraightDrag) {
            box = {scales.area.left(), box.top(), scales.area.width(), box.height()};
        }
        QColor inside = figure_.x.text;
        inside.setAlphaF(0.15F);
        painter.fillRect(box, inside);
        painter.setPen(QPen(figure_.x.text, 1.0));
        painter.drawRect(box);
    } else if (!pointed_.empty()) {
        drawPointed(painter);
    }
    if (frame_.isValid()) {
        painter.setPen(QPen(frame_, 1.0));
        painter.setBrush(Qt::NoBrush);
        painter.drawRoundedRect(QRectF(rect()).adjusted(0.5, 0.5, -0.5, -0.5), 6.0, 6.0);
    }
}

void
FigureView::drawPointed(QPainter& painter) const
{
    const Shown now = shown();
    const Scales scales{plotArea(figure_, now, size(), font()), now};
    const QFont font = sized(this->font(), figure_.x.textSize);
    const QFontMetricsF metrics(font);
    painter.setFont(font);
    const Trace& lead = figure_.traces[pointed_.front().trace];
    const double x = lead.x[pointed_.front().k];
    struct Row
    {
        const Trace* trace;
        QString text;
    };
    std::vector<Row> rows;
    QString head;
    if (figure_.together) {
        head = valueText(figure_.x, x, scales.shown.x);
    }
    double wide = metrics.horizontalAdvance(head);
    double lines = head.isEmpty() ? 0.0 : 1.0;
    for (const Point& point : pointed_) {
        const Trace& trace = figure_.traces[point.trace];
        QString text = hoverTextOf(figure_, trace, point.k, scales.shown.x, scales.shown.y);
        if (figure_.together) {
            text = tr("%1: %2").arg(trace.name, text);
        }
        for (const QString& line : text.split(u'\n')) {
            wide = std::max(wide, metrics.horizontalAdvance(line) + (figure_.together ? kSwatch : 0.0));
            lines += 1.0;
        }
        rows.push_back({&trace, text});
        painter.setPen(QPen(figure_.hoverBack, 1.5));
        painter.setBrush(trace.lines ? trace.colour : trace.markerColour);
        painter.drawEllipse(QPointF(scales.x(trace.x[point.k]), scales.y(trace.y[point.k])), 4.0, 4.0);
    }
    const double at = scales.x(x);
    if (figure_.together) {
        painter.setPen(QPen(figure_.x.text, 1.0, Qt::DotLine));
        painter.drawLine(QLineF(at, scales.area.top(), at, scales.area.bottom()));
    }
    QRectF box(0.0, 0.0, wide + 2.0 * kGap, lines * metrics.height() + kGap);
    double left = at + 1.5 * kGap;
    if (left + box.width() > width()) {
        left = std::max(0.0, at - 1.5 * kGap - box.width());
    }
    box.moveTo(left, std::clamp(pointer_.y() - 0.5 * box.height(), 0.0, std::max(0.0, height() - box.height())));
    painter.setPen(QPen(figure_.hoverBorder, 1.0));
    painter.setBrush(figure_.hoverBack);
    painter.drawRoundedRect(box, 3.0, 3.0);
    painter.setPen(figure_.text);
    QPointF pen(box.left() + kGap, box.top() + 0.5 * kGap + metrics.ascent());
    if (!head.isEmpty()) {
        painter.drawText(pen, head);
        pen.ry() += metrics.height();
    }
    for (const Row& row : rows) {
        double indent = 0.0;
        if (figure_.together) {
            QPen stroke = penOf(*row.trace);
            stroke.setWidthF(std::min(row.trace->width, 3.0));
            painter.setPen(stroke);
            const double middle = pen.y() - 0.35 * metrics.ascent();
            painter.drawLine(QLineF(pen.x(), middle, pen.x() + kSwatch - 6.0, middle));
            painter.setPen(figure_.text);
            indent = kSwatch;
        }
        for (const QString& line : row.text.split(u'\n')) {
            painter.drawText(pen + QPointF(indent, 0.0), line);
            pen.ry() += metrics.height();
        }
    }
}

std::vector<FigureView::Point>
FigureView::pointsAt(QPointF at) const
{
    std::vector<Point> points;
    const Shown now = shown();
    const Scales scales{plotArea(figure_, now, size(), font()), now};
    if (!scales.area.contains(at)) {
        return points;
    }
    const double x = scales.xAt(at.x());
    if (!figure_.together) {
        double best = kReach * kReach;
        Point found{figure_.traces.size(), 0};
        for (std::size_t t = 0; t < figure_.traces.size(); ++t) {
            const Trace& trace = figure_.traces[t];
            if (!trace.visible || !trace.hovers) {
                continue;
            }
            const Range near{scales.xAt(at.x() - kReach), scales.xAt(at.x() + kReach)};
            const auto [first, last] = inView(trace, near);
            for (std::size_t k = first; k < last; ++k) {
                const double dx = scales.x(trace.x[k]) - at.x();
                const double dy = scales.y(trace.y[k]) - at.y();
                if (dx * dx + dy * dy < best) {
                    best = dx * dx + dy * dy;
                    found = {t, k};
                }
            }
        }
        if (found.trace < figure_.traces.size()) {
            points.push_back(found);
        }
        return points;
    }
    double nearest = std::numeric_limits<double>::infinity();
    for (std::size_t t = 0; t < figure_.traces.size(); ++t) {
        const Trace& trace = figure_.traces[t];
        if (!trace.visible || !trace.hovers) {
            continue;
        }
        const std::size_t k = nearestPoint(trace, x);
        if (k < trace.x.size()) {
            points.push_back({t, k});
            nearest = std::min(nearest, std::abs(trace.x[k] - x));
        }
    }
    // The point nearest to the pointer leads: its x is the one the texts are for.
    std::stable_partition(points.begin(), points.end(), [&](const Point& point) {
        return std::abs(figure_.traces[point.trace].x[point.k] - x) == nearest;
    });
    return points;
}

int
FigureView::legendEntryAt(QPointF at) const
{
    for (const LegendEntry& entry : legendEntries(figure_, plotArea(figure_, shown(), size(), font()), size(), font())) {
        if (entry.box.contains(at)) {
            return static_cast<int>(entry.trace);
        }
    }
    return -1;
}

void
FigureView::toggle(std::size_t trace, bool alone)
{
    const auto same = [&](std::size_t k) {
        const QString& group = figure_.traces[trace].group;
        return k == trace || (!group.isEmpty() && figure_.traces[k].group == group);
    };
    if (alone) { // a double click: only this one, or all again
        bool others = false;
        for (std::size_t k = 0; k < figure_.traces.size(); ++k) {
            others = others || (!same(k) && figure_.traces[k].visible);
        }
        for (std::size_t k = 0; k < figure_.traces.size(); ++k) {
            figure_.traces[k].visible = same(k) || !others;
        }
    } else {
        const bool on = !figure_.traces[trace].visible;
        for (std::size_t k = 0; k < figure_.traces.size(); ++k) {
            if (same(k)) {
                figure_.traces[k].visible = on;
            }
        }
    }
    pointed_.clear();
    redraw();
}

void
FigureView::placeButtons()
{
    int left = width() - 4;
    for (std::size_t k = buttons_.size(); k-- > 0;) {
        if (k == 4 && !lineage_) {
            buttons_[k]->hide();
            continue;
        }
        left -= kButton;
        buttons_[k]->move(left, 4);
        buttons_[k]->raise();
    }
}

void
FigureView::resizeEvent(QResizeEvent*)
{
    drawn_ = {};
    placeButtons();
}

void
FigureView::changeEvent(QEvent* event)
{
    if (event->type() == QEvent::FontChange || event->type() == QEvent::DevicePixelRatioChange) {
        redraw();
    }
    QWidget::changeEvent(event);
}

void
FigureView::enterEvent(QEnterEvent*)
{
    if (figure_.traces.empty()) {
        return;
    }
    placeButtons();
    for (std::size_t k = 0; k < buttons_.size(); ++k) {
        buttons_[k]->setVisible(k != 4 || lineage_);
    }
}

void
FigureView::leaveEvent(QEvent*)
{
    for (QAbstractButton* button : buttons_) {
        button->hide();
    }
    if (!pointed_.empty()) {
        pointed_.clear();
        update();
        emit hovered(std::numeric_limits<double>::quiet_NaN());
    }
}

void
FigureView::mousePressEvent(QMouseEvent* event)
{
    if (event->button() == Qt::LeftButton) {
        pressed_ = event->position();
        atPress_ = shown();
    }
}

void
FigureView::mouseMoveEvent(QMouseEvent* event)
{
    pointer_ = event->position();
    const QRectF area = plotArea(figure_, shown(), size(), font());
    if (pressed_ && area.contains(*pressed_)) {
        const QPointF way = pointer_ - *pressed_;
        dragging_ = dragging_ || QPointF::dotProduct(way, way) >= kLeastDrag * kLeastDrag;
        if (dragging_ && panning_) {
            const double dx = way.x() / area.width() * (atPress_.x.second - atPress_.x.first);
            const double dy = way.y() / area.height() * (atPress_.y.second - atPress_.y.first);
            setRanges(Range{atPress_.x.first - dx, atPress_.x.second - dx},
                      Range{atPress_.y.first + dy, atPress_.y.second + dy});
        }
        update();
        return;
    }
    const bool before = !pointed_.empty();
    pointed_ = pointsAt(pointer_);
    setCursor(legendEntryAt(pointer_) >= 0                    ? Qt::PointingHandCursor
              : area.contains(pointer_) && !figure_.traces.empty() ? (panning_ ? Qt::OpenHandCursor : Qt::CrossCursor)
                                                                   : Qt::ArrowCursor);
    if (!pointed_.empty()) {
        emit hovered(figure_.traces[pointed_.front().trace].x[pointed_.front().k]);
    } else if (before) {
        emit hovered(std::numeric_limits<double>::quiet_NaN());
    }
    if (before || !pointed_.empty()) {
        update();
    }
}

void
FigureView::mouseReleaseEvent(QMouseEvent* event)
{
    if (event->button() != Qt::LeftButton || !pressed_) {
        return;
    }
    const QPointF from = *pressed_;
    const QPointF to = event->position();
    pressed_.reset();
    const bool dragged = std::exchange(dragging_, false);
    if (!dragged) {
        if (const int entry = legendEntryAt(to); entry >= 0) {
            toggle(static_cast<std::size_t>(entry), false);
            return;
        }
        if (const auto points = pointsAt(to); points.empty()) {
            emit selected();
        } else {
            emit clicked(figure_.traces[points.front().trace].x[points.front().k]);
        }
        return;
    }
    update();
    if (panning_) {
        return;
    }
    const Shown now = shown();
    const Scales scales{plotArea(figure_, now, size(), font()), now};
    const QRectF box = boxOf(from, to, scales.area);
    std::optional<Range> x = x_;
    std::optional<Range> y = y_;
    const bool flat = box.height() < kStraightDrag && box.width() > box.height();
    const bool thin = !flat && box.width() < kStraightDrag;
    if (!thin) {
        x = Range{scales.xAt(box.left()), scales.xAt(box.right())};
    }
    if (!flat) {
        y = Range{scales.yAt(box.bottom()), scales.yAt(box.top())};
    }
    setRanges(x, y);
}

void
FigureView::mouseDoubleClickEvent(QMouseEvent* event)
{
    if (const int entry = legendEntryAt(event->position()); entry >= 0) {
        toggle(static_cast<std::size_t>(entry), false); // the first click of the two
        toggle(static_cast<std::size_t>(entry), true);
    } else if (plotArea(figure_, shown(), size(), font()).contains(event->position())) {
        setRanges({}, {});
    }
}

} // namespace sms
