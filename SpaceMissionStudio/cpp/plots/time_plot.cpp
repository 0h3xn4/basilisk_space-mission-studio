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

#include "time_plot.h"

#include "decimation.h"

#include <QFontMetricsF>
#include <QLineF>
#include <QList>
#include <QLocale>
#include <QMouseEvent>
#include <QPainter>
#include <QWheelEvent>

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>

namespace sms {

namespace {

// The categorical palettes of gui/theme/palettes.py, in their fixed order.
constexpr std::array<QRgb, 8> kLight{0xff4c32d4, 0xff839a0d, 0xff922116, 0xff0aa39c,
                                     0xffb40677, 0xff9780f7, 0xff7d4e9d, 0xffd042c9};
constexpr std::array<QRgb, 8> kDark{0xff7766ff, 0xff9ca30d, 0xffb66776, 0xff36a9a3,
                                    0xffde28ba, 0xffcc8fed, 0xff7e75b8, 0xffc742d0};
constexpr double kGap = 8.0;          // [px]
constexpr double kMarkDistance = 90;  // [px] about, between two marks of the time axis
constexpr double kLeastSpan = 1.0e-6; // [s] the closest zoom

/// Seconds, or hours or days for a longer span: the divisor and the unit's name.
std::pair<double, QString>
timeUnit(double span_s)
{
    if (span_s >= 3.0 * 86400.0) {
        return {86400.0, QStringLiteral("d")};
    }
    if (span_s >= 2.0 * 3600.0) {
        return {3600.0, QStringLiteral("h")};
    }
    return {1.0, QStringLiteral("s")};
}

QString
markText(double value, double step)
{
    if (std::abs(value) < 1.0e-9 * step) {
        value = 0.0;
    }
    const double size = std::max(std::abs(value), step);
    if (size >= 1.0e6 || size < 1.0e-4) {
        return QLocale::c().toString(value, 'g', 5);
    }
    const int decimals = std::max(0, static_cast<int>(std::ceil(-std::log10(step) - 1.0e-9)));
    return QLocale::c().toString(value, 'f', decimals).remove(u',');
}

} // namespace

std::vector<double>
axisMarks(double low, double high, int wanted)
{
    std::vector<double> marks;
    if (!(high > low) || !std::isfinite(high - low) || wanted < 1) {
        return marks;
    }
    const double rough = (high - low) / wanted;
    const double power = std::pow(10.0, std::floor(std::log10(rough)));
    double step = 10.0 * power;
    for (const double factor : {1.0, 2.0, 5.0}) {
        if (factor * power >= rough) {
            step = factor * power;
            break;
        }
    }
    const double first = std::ceil(low / step - 1.0e-9);
    for (int k = 0; (first + k) * step <= high + 1.0e-9 * step; ++k) {
        marks.push_back((first + k) * step);
    }
    return marks;
}

TimePlot::TimePlot(QWidget* parent)
  : QWidget(parent)
{
    setObjectName(QStringLiteral("TimePlot"));
    setBackgroundRole(QPalette::Base);
    setAutoFillBackground(true);
}

void
TimePlot::setTitle(const QString& title, const QString& units)
{
    title_ = title;
    units_ = units;
    setAccessibleName(title);
    update();
}

void
TimePlot::setLines(std::vector<PlotLine> lines)
{
    for (PlotLine& line : lines) { // a line without a value for each time would be read past its end
        const std::size_t count = std::min(line.time_s.size(), line.values.size());
        line.time_s.resize(count);
        line.values.resize(count);
    }
    lines_ = std::move(lines);
    all_ = true;
    update();
}

void
TimePlot::append(std::size_t index, const std::vector<double>& time_s, const std::vector<double>& values)
{
    if (index >= lines_.size() || time_s.size() != values.size()) {
        return;
    }
    PlotLine& line = lines_[index];
    line.time_s.insert(line.time_s.end(), time_s.begin(), time_s.end());
    line.values.insert(line.values.end(), values.begin(), values.end());
    update();
}

std::pair<double, double>
TimePlot::fullTimeRange() const
{
    double low = std::numeric_limits<double>::infinity();
    double high = -low;
    for (const PlotLine& line : lines_) {
        if (!line.time_s.empty()) {
            low = std::min(low, line.time_s.front());
            high = std::max(high, line.time_s.back());
        }
    }
    return high > low ? std::pair{low, high} : std::pair{0.0, 1.0};
}

std::pair<double, double>
TimePlot::timeRange() const
{
    return all_ ? fullTimeRange() : std::pair{from_s_, to_s_};
}

std::pair<double, double>
TimePlot::valueRange() const
{
    const auto [from, to] = timeRange();
    double low = std::numeric_limits<double>::infinity();
    double high = -low;
    for (const PlotLine& line : lines_) {
        const auto first = std::lower_bound(line.time_s.begin(), line.time_s.end(), from) - line.time_s.begin();
        const auto last = std::upper_bound(line.time_s.begin(), line.time_s.end(), to) - line.time_s.begin();
        for (auto i = first; i < last; ++i) {
            const double value = line.values[static_cast<std::size_t>(i)];
            if (std::isfinite(value)) {
                low = std::min(low, value);
                high = std::max(high, value);
            }
        }
    }
    if (!(high >= low)) {
        return {0.0, 1.0};
    }
    // A constant line gets room around it, not the rounding noise of its last digits.
    const double least = std::max(1.0e-9 * std::max(std::abs(low), std::abs(high)), 1.0e-12);
    const double margin = high - low > least ? 0.05 * (high - low) : std::max(0.05 * std::abs(high), 0.5e-6);
    return {low - margin, high + margin};
}

void
TimePlot::showTimeRange(double from_s, double to_s)
{
    if (std::isfinite(from_s) && std::isfinite(to_s) && to_s - from_s >= kLeastSpan) {
        all_ = false;
        from_s_ = from_s;
        to_s_ = to_s;
        update();
    }
}

void
TimePlot::showAll()
{
    all_ = true;
    update();
}

QRectF
TimePlot::area() const
{
    const QFontMetricsF metrics(font());
    const double left = metrics.horizontalAdvance(QStringLiteral("-0.0000e+00")) + 2.0 * kGap;
    const double top = 2.0 * metrics.height() + 3.0 * kGap;
    const double bottom = 2.0 * metrics.height() + 3.0 * kGap;
    return QRectF(rect()).adjusted(left, top, -2.0 * kGap, -bottom);
}

void
TimePlot::paintEvent(QPaintEvent*)
{
    QPainter painter(this);
    const QRectF plot = area();
    if (plot.width() < 20.0 || plot.height() < 20.0) {
        return;
    }
    const QPalette colours = palette();
    const QColor text = colours.color(QPalette::Text);
    QColor grid = text;
    grid.setAlphaF(0.15F);
    const bool dark = colours.color(QPalette::Base).lightnessF() < 0.5F;
    const auto& inks = dark ? kDark : kLight;
    const QFontMetricsF metrics(font());

    painter.setPen(text);
    painter.drawText(QRectF(plot.left(), kGap, plot.width(), metrics.height()), Qt::AlignLeft,
                     units_.isEmpty() ? title_ : tr("%1 [%2]").arg(title_, units_));

    const auto [from, to] = timeRange();
    const auto [low, high] = valueRange();
    const auto x = [&, from = from, to = to](double t) { return plot.left() + (t - from) / (to - from) * plot.width(); };
    const auto y = [&, low = low, high = high](double v) {
        return plot.bottom() - (v - low) / (high - low) * plot.height();
    };

    const auto [divisor, unit] = timeUnit(to - from);
    const auto times = axisMarks(from / divisor, to / divisor, std::max(2, static_cast<int>(plot.width() / kMarkDistance)));
    const auto values = axisMarks(low, high, std::max(2, static_cast<int>(plot.height() / (3.0 * metrics.height()))));
    for (const double mark : times) {
        const double at = x(mark * divisor);
        painter.setPen(QPen(grid, 1.0));
        painter.drawLine(QPointF(at, plot.top()), QPointF(at, plot.bottom()));
        painter.setPen(text);
        painter.drawText(QRectF(at - kMarkDistance / 2, plot.bottom() + kGap / 2, kMarkDistance, metrics.height()),
                         Qt::AlignHCenter, markText(mark, times.size() > 1 ? times[1] - times[0] : 1.0));
    }
    for (const double mark : values) {
        const double at = y(mark);
        painter.setPen(QPen(grid, 1.0));
        painter.drawLine(QPointF(plot.left(), at), QPointF(plot.right(), at));
        painter.setPen(text);
        painter.drawText(QRectF(0.0, at - metrics.height() / 2, plot.left() - kGap, metrics.height()), Qt::AlignRight,
                         markText(mark, values.size() > 1 ? values[1] - values[0] : 1.0));
    }
    painter.drawText(QRectF(plot.left(), plot.bottom() + metrics.height() + kGap, plot.width(), metrics.height()),
                     Qt::AlignHCenter, tr("Time since start [%1]").arg(unit));

    double legend = plot.left();
    for (std::size_t k = 0; k < lines_.size(); ++k) {
        const PlotLine& line = lines_[k];
        const QPen pen(QColor(inks[k % inks.size()]), 1.5);
        if (lines_.size() > 1) {
            const double middle = 1.5 * metrics.height() + 2.0 * kGap;
            painter.setPen(pen);
            painter.drawLine(QPointF(legend, middle), QPointF(legend + 2.0 * kGap, middle));
            painter.setPen(text);
            const double wide = metrics.horizontalAdvance(line.name);
            painter.drawText(QRectF(legend + 3.0 * kGap, middle - metrics.height() / 2, wide + 1.0, metrics.height()),
                             Qt::AlignLeft, line.name);
            legend += wide + 5.0 * kGap;
        }
        // The samples in view, and one on each side so that the line reaches the plot's edge.
        auto first = std::lower_bound(line.time_s.begin(), line.time_s.end(), from) - line.time_s.begin();
        auto last = std::upper_bound(line.time_s.begin(), line.time_s.end(), to) - line.time_s.begin();
        first = std::max<std::ptrdiff_t>(0, first - 1);
        last = std::min<std::ptrdiff_t>(static_cast<std::ptrdiff_t>(line.time_s.size()), last + 1);
        if (last <= first) {
            continue;
        }
        const auto keep = displayIndices({line.values.data() + first, static_cast<std::size_t>(last - first)},
                                         2 * static_cast<std::size_t>(plot.width()) + 2);
        painter.save();
        painter.setClipRect(plot);
        painter.setRenderHint(QPainter::Antialiasing);
        painter.setPen(pen);
        // Piece by piece, not as one polyline: Qt's software painter takes 250 times as long to stroke a dense
        // polyline wider than a pixel (4.9 s against 0.02 s for 2,200 points).
        QList<QLineF> pieces;
        pieces.reserve(static_cast<qsizetype>(keep.size()));
        QPointF before;
        bool joined = false;
        for (const std::int64_t kept : keep) {
            const auto sample = static_cast<std::size_t>(first + kept);
            const double value = line.values[sample];
            if (!std::isfinite(value)) { // a gap where there is no value
                joined = false;
                continue;
            }
            const QPointF here(x(line.time_s[sample]), y(value));
            if (joined) {
                pieces << QLineF(before, here);
            }
            before = here;
            joined = true;
        }
        painter.drawLines(pieces);
        painter.restore();
    }
}

void
TimePlot::wheelEvent(QWheelEvent* event)
{
    const QRectF plot = area();
    const auto [from, to] = timeRange();
    const auto [first, last] = fullTimeRange();
    const double factor = std::pow(0.8, event->angleDelta().y() / 120.0);
    const double pointed = from + std::clamp((event->position().x() - plot.left()) / plot.width(), 0.0, 1.0) * (to - from);
    const double start = std::max(first, pointed - (pointed - from) * factor);
    const double end = std::min(last, pointed + (to - pointed) * factor);
    if (start <= first && end >= last) {
        showAll();
    } else {
        showTimeRange(start, end);
    }
    event->accept();
}

void
TimePlot::mousePressEvent(QMouseEvent* event)
{
    dragged_ = event->position().x();
}

void
TimePlot::mouseMoveEvent(QMouseEvent* event)
{
    if (all_ || !(event->buttons() & Qt::LeftButton)) {
        return;
    }
    const auto [first, last] = fullTimeRange();
    const double span = to_s_ - from_s_;
    double moved = (dragged_ - event->position().x()) / area().width() * span;
    moved = std::clamp(moved, std::min(0.0, first - from_s_), std::max(0.0, last - to_s_));
    dragged_ = event->position().x();
    showTimeRange(from_s_ + moved, to_s_ + moved);
}

void
TimePlot::mouseDoubleClickEvent(QMouseEvent*)
{
    showAll();
}

} // namespace sms
