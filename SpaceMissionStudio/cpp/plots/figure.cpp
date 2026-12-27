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

#include "figure.h"

#include "time_plot.h"

#include <QDateTime>
#include <QJsonArray>
#include <QLocale>
#include <QRegularExpression>
#include <QTimeZone>

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>

namespace sms {

namespace {

/// Numbers with a comma between the thousands, whatever the computer's language. (Qt's "C" locale leaves it out.)
const QLocale&
numbers()
{
    static const QLocale locale(QLocale::English, QLocale::UnitedStates);
    return locale;
}

constexpr double kDay = 86400.0e3; // [ms]
constexpr double kInfinity = std::numeric_limits<double>::infinity();

Qt::PenStyle
readDash(const QString& name)
{
    if (name == u"dash" || name == u"longdash") {
        return Qt::DashLine;
    }
    if (name == u"dot") {
        return Qt::DotLine;
    }
    return name == u"dashdot" ? Qt::DashDotLine : Qt::SolidLine;
}

QString
plain(QString html)
{
    static const QRegularExpression tags(QStringLiteral("<[^>]*>"));
    html.replace(QStringLiteral("<br>"), QStringLiteral("\n")).remove(tags);
    return html.replace(QStringLiteral("&lt;"), QStringLiteral("<"))
      .replace(QStringLiteral("&gt;"), QStringLiteral(">"))
      .replace(QStringLiteral("&amp;"), QStringLiteral("&"));
}

std::vector<double>
readArray(const QJsonValue& value, const std::vector<std::span<const double>>& arrays)
{
    const int k = value[QStringLiteral("array")].toInt(-1);
    if (k < 0 || static_cast<std::size_t>(k) >= arrays.size()) {
        return {};
    }
    const auto& given = arrays[static_cast<std::size_t>(k)];
    return {given.begin(), given.end()};
}

Axis
readAxis(const QJsonObject& spec, const QColor& text)
{
    Axis axis;
    axis.title = plain(spec[u"title"][u"text"].toString());
    axis.visible = spec[u"visible"].toBool(true);
    axis.grouped = spec[u"separatethousands"].toBool(false);
    axis.grid = readColour(spec[u"gridcolor"].toString(), QColor(128, 128, 128, 60));
    axis.zero = readColour(spec[u"zerolinecolor"].toString(), axis.grid);
    axis.text = readColour(spec[u"tickfont"][u"color"].toString(), text);
    axis.textSize = spec[u"tickfont"][u"size"].toDouble(12.0);
    const QString type = spec[u"type"].toString();
    axis.kind = type == u"date" ? Axis::Kind::Date : type == u"category" ? Axis::Kind::Names : Axis::Kind::Number;
    for (const QJsonValue name : spec[u"names"].toArray()) {
        axis.names << name.toString();
    }
    const QJsonArray range = spec[u"range"].toArray();
    if (range.size() == 2 && range[0].isDouble() && range[1].isDouble() && range[1].toDouble() > range[0].toDouble()) {
        axis.fixed = true;
        axis.range = {range[0].toDouble(), range[1].toDouble()};
    }
    const QJsonValue include = spec[u"autorangeoptions"][u"include"];
    for (const QJsonValue value : include.toArray()) {
        axis.include.push_back(value.toDouble());
    }
    if (include.isDouble()) {
        axis.include.push_back(include.toDouble());
    }
    if (spec[u"rangemode"].toString() == u"tozero") {
        axis.include.push_back(0.0);
    }
    return axis;
}

Trace
readTrace(const QJsonObject& spec, const std::vector<std::span<const double>>& arrays, const QColor& next)
{
    Trace trace;
    trace.name = plain(spec[u"name"].toString());
    trace.group = spec[u"legendgroup"].toString();
    trace.x = readArray(spec[u"x"], arrays);
    trace.y = readArray(spec[u"y"], arrays);
    const std::size_t count = std::min(trace.x.size(), trace.y.size());
    trace.x.resize(count); // a point without both cannot be drawn
    trace.y.resize(count);
    trace.custom = readArray(spec[u"customdata"], arrays);
    trace.hoverText = spec[u"hovertemplate"].toString();
    trace.hovers = spec[u"hoverinfo"].toString() != u"skip";
    const QString mode = spec[u"mode"].toString(QStringLiteral("lines"));
    trace.lines = mode.contains(u"lines");
    trace.markers = mode.contains(u"markers");
    trace.inLegend = spec[u"showlegend"].toBool(true);
    trace.visible = spec[u"visible"].isUndefined() || spec[u"visible"].toBool(false);
    trace.opacity = spec[u"opacity"].toDouble(1.0);
    const QJsonValue line = spec[u"line"];
    trace.colour = readColour(line[u"color"].toString(), next);
    trace.width = line[u"width"].toDouble(2.0);
    trace.dash = readDash(line[u"dash"].toString());
    trace.steps = line[u"shape"].toString() == u"hv";
    const QJsonValue marker = spec[u"marker"];
    trace.ticks = marker[u"symbol"].toString().startsWith(u"line-ns");
    const QString stroke = marker[u"line"][u"color"].toString();
    trace.markerColour = readColour(trace.ticks ? stroke : marker[u"color"].toString(), trace.colour);
    trace.markerColour.setAlphaF(trace.markerColour.alphaF() * static_cast<float>(marker[u"opacity"].toDouble(1.0)));
    trace.markerSize = marker[u"size"].toDouble(6.0);
    double before = -kInfinity;
    for (const double x : trace.x) {
        if (!(x >= before)) { // a gap (NaN) as well: the search needs every value
            trace.rising = false;
            break;
        }
        before = x;
    }
    return trace;
}

QString
formatted(double value, const QString& format)
{
    if (!std::isfinite(value)) {
        return QStringLiteral("–");
    }
    static const QRegularExpression shape(QStringLiteral("^(,?)(?:\\.(\\d+))?([efgd%]?)$"));
    const auto match = shape.match(format);
    if (format.isEmpty() || !match.hasMatch()) {
        return numbers().toString(value, 'g', 6).remove(u',');
    }
    const QString digits = match.captured(2);
    const QString letter = match.captured(3).isEmpty() ? QStringLiteral("g") : match.captured(3);
    const char kind = letter[0].toLatin1();
    QString text;
    if (kind == 'd') {
        text = numbers().toString(value, 'f', 0);
    } else if (kind == '%') {
        text = numbers().toString(100.0 * value, 'f', digits.isEmpty() ? 6 : digits.toInt()) + u'%';
    } else {
        text = numbers().toString(value, kind, digits.isEmpty() ? 6 : digits.toInt());
    }
    return match.captured(1).isEmpty() ? text.remove(u',') : text;
}

QString
dateText(double ms, const char* format)
{
    return QDateTime::fromMSecsSinceEpoch(std::llround(ms), QTimeZone::UTC).toString(QString::fromLatin1(format));
}

std::vector<AxisMark>
dateMarks(Range shown, int wanted)
{
    struct Step
    {
        double ms;
        const char* format;
    };
    static constexpr std::array<Step, 26> kSteps{{{1.0, "HH:mm:ss.zzz"},
                                                  {10.0, "HH:mm:ss.zzz"},
                                                  {100.0, "HH:mm:ss.zzz"},
                                                  {1.0e3, "HH:mm:ss"},
                                                  {2.0e3, "HH:mm:ss"},
                                                  {5.0e3, "HH:mm:ss"},
                                                  {10.0e3, "HH:mm:ss"},
                                                  {15.0e3, "HH:mm:ss"},
                                                  {30.0e3, "HH:mm:ss"},
                                                  {60.0e3, "HH:mm"},
                                                  {120.0e3, "HH:mm"},
                                                  {300.0e3, "HH:mm"},
                                                  {600.0e3, "HH:mm"},
                                                  {900.0e3, "HH:mm"},
                                                  {1800.0e3, "HH:mm"},
                                                  {3600.0e3, "HH:mm"},
                                                  {2.0 * 3600.0e3, "HH:mm"},
                                                  {3.0 * 3600.0e3, "HH:mm"},
                                                  {6.0 * 3600.0e3, "HH:mm"},
                                                  {12.0 * 3600.0e3, "HH:mm"},
                                                  {kDay, "MMM d"},
                                                  {2.0 * kDay, "MMM d"},
                                                  {5.0 * kDay, "MMM d"},
                                                  {7.0 * kDay, "MMM d"},
                                                  {14.0 * kDay, "MMM d"},
                                                  {28.0 * kDay, "MMM d"}}};
    std::vector<AxisMark> marks;
    const double rough = (shown.second - shown.first) / wanted;
    const auto add = [&](double at, const char* format, bool first) {
        // The day under the first mark and under each midnight, the year under the first mark and each January.
        const bool midnight = at == kDay * std::floor(at / kDay);
        QString text = dateText(at, format);
        const bool ofDays = format[0] == 'M' || format[0] == 'y';
        if (!ofDays && (first || midnight)) {
            text += dateText(at, "\nMMM d, yyyy");
        } else if (ofDays && format[0] == 'M' && (first || dateText(at, "MM") == u"01")) {
            text += dateText(at, "\nyyyy");
        }
        marks.push_back({at, text});
    };
    for (const Step& step : kSteps) {
        if (step.ms >= rough) {
            for (double at = std::ceil(shown.first / step.ms) * step.ms; at <= shown.second; at += step.ms) {
                add(at, step.format, marks.empty());
            }
            return marks;
        }
    }
    int months = 1;
    for (const int more : {1, 2, 3, 6, 12, 24, 60, 120, 240}) {
        months = more;
        if (months * 30.5 * kDay >= rough) {
            break;
        }
    }
    const QDate start = QDateTime::fromMSecsSinceEpoch(std::llround(shown.first), QTimeZone::UTC).date();
    QDate at(start.year() - (months > 12 ? start.year() % (months / 12) : 0), 1, 1);
    for (int guard = 0; guard < 4000; ++guard, at = at.addMonths(months)) {
        const auto ms = static_cast<double>(QDateTime(at, QTime(0, 0), QTimeZone::UTC).toMSecsSinceEpoch());
        if (ms > shown.second) {
            break;
        }
        if (ms >= shown.first) {
            add(ms, months >= 12 ? "yyyy" : "MMM", marks.empty());
        }
    }
    return marks;
}

QString
numberText(double value, double step, bool grouped)
{
    if (std::abs(value) < 1.0e-9 * step) {
        value = 0.0;
    }
    // Never a power of ten for a size people read as digits (the complaint that started the plots).
    const int decimals = std::clamp(static_cast<int>(std::ceil(-std::log10(step) - 1.0e-9)), 0, 15);
    const bool far = std::abs(value) >= 1.0e15 || decimals > 12;
    QString text = far ? numbers().toString(value, 'g', 6) : numbers().toString(value, 'f', decimals);
    if (!grouped) {
        text.remove(u',');
    }
    return text.replace(u'-', QStringLiteral("−"));
}

} // namespace

QColor
readColour(const QString& css, const QColor& otherwise)
{
    static const QRegularExpression rgba(
      QStringLiteral("^rgba?\\(\\s*([\\d.]+)\\s*,\\s*([\\d.]+)\\s*,\\s*([\\d.]+)\\s*(?:,\\s*([\\d.]+)\\s*)?\\)$"));
    if (const auto match = rgba.match(css); match.hasMatch()) {
        QColor colour(static_cast<int>(match.captured(1).toDouble()),
                      static_cast<int>(match.captured(2).toDouble()),
                      static_cast<int>(match.captured(3).toDouble()));
        colour.setAlphaF(match.captured(4).isEmpty() ? 1.0F : match.captured(4).toFloat());
        return colour;
    }
    const QColor colour = QColor::fromString(css);
    return css.isEmpty() || !colour.isValid() ? otherwise : colour;
}

Figure
readFigure(const QJsonObject& spec, const std::vector<std::span<const double>>& arrays)
{
    Figure figure;
    const QJsonObject layout = spec[u"layout"].toObject();
    figure.text = readColour(layout[u"font"][u"color"].toString(), Qt::black);
    const QStringList title = plain(layout[u"title"][u"text"].toString()).split(u'\n');
    figure.title = title.value(0);
    figure.subtitle = title.value(1);
    figure.titleSize = layout[u"title"][u"font"][u"size"].toDouble(15.0);
    figure.titleColour = readColour(layout[u"title"][u"font"][u"color"].toString(), figure.text);
    const QJsonValue margin = layout[u"margin"];
    figure.margin = {margin[u"l"].toDouble(80.0), margin[u"t"].toDouble(100.0), margin[u"r"].toDouble(80.0),
                     margin[u"b"].toDouble(80.0)};
    figure.x = readAxis(layout[u"xaxis"].toObject(), figure.text);
    figure.y = readAxis(layout[u"yaxis"].toObject(), figure.text);
    figure.subtitleColour = figure.x.text;

    const QJsonArray colours = layout[u"colorway"].toArray();
    for (const QJsonValue trace : spec[u"data"].toArray()) {
        const auto k = static_cast<qsizetype>(figure.traces.size());
        const QColor next = colours.isEmpty() ? figure.text : readColour(colours[k % colours.size()].toString());
        figure.traces.push_back(readTrace(trace.toObject(), arrays, next));
    }
    for (const QJsonValue shape : layout[u"shapes"].toArray()) {
        Mark mark;
        mark.band = shape[u"type"].toString() == u"rect";
        mark.from = shape[u"x0"].toDouble();
        mark.to = shape[u"x1"].toDouble();
        mark.colour = readColour(mark.band ? shape[u"fillcolor"].toString() : shape[u"line"][u"color"].toString(), figure.x.grid);
        mark.width = shape[u"line"][u"width"].toDouble(1.0);
        mark.opacity = shape[u"opacity"].toDouble(1.0);
        mark.dash = readDash(shape[u"line"][u"dash"].toString());
        figure.marks.push_back(mark);
    }
    if (const QJsonArray notes = layout[u"annotations"].toArray(); !notes.isEmpty()) {
        figure.note = plain(notes[0][u"text"].toString());
    }
    const QJsonValue legend = layout[u"legend"];
    figure.legend = layout[u"showlegend"].toBool(figure.traces.size() > 1);
    if (legend[u"orientation"].toString() == u"h") {
        figure.legendPlace = legend[u"y"].toDouble(-0.1) < 0.5 ? Figure::LegendPlace::Below : Figure::LegendPlace::Above;
    }
    figure.together = layout[u"hovermode"].toString().endsWith(u"unified");
    const QJsonValue hover = layout[u"hoverlabel"];
    figure.hoverBack = readColour(hover[u"bgcolor"].toString(), Qt::white);
    figure.hoverBorder = readColour(hover[u"bordercolor"].toString(), figure.x.grid);
    return figure;
}

Range
autoRange(const Figure& figure, bool ofX)
{
    const Axis& axis = ofX ? figure.x : figure.y;
    if (axis.kind == Axis::Kind::Names) {
        return {-0.5, std::max(0.5, static_cast<double>(axis.names.size()) - 0.5)};
    }
    double low = kInfinity;
    double high = -kInfinity;
    bool dots = false;
    for (const Trace& trace : figure.traces) {
        if (!trace.visible) {
            continue;
        }
        const auto& values = ofX ? trace.x : trace.y;
        for (const double value : values) {
            if (std::isfinite(value)) {
                low = std::min(low, value);
                high = std::max(high, value);
            }
        }
        dots = dots || trace.markers;
    }
    for (const double value : axis.include) {
        low = std::min(low, value);
        high = std::max(high, value);
    }
    if (!(high >= low)) {
        return {0.0, 1.0};
    }
    if (!(high > low)) {
        const double room = axis.kind == Axis::Kind::Date ? 1.0e3 : 1.0;
        return {low - room, high + room};
    }
    const double room = ofX && !dots ? 0.0 : 0.055 * (high - low); // as Plotly: none beside the ends of a line
    const bool fromZero = low == 0.0 && !axis.include.empty();
    return {fromZero ? low : low - room, high + room};
}

std::vector<AxisMark>
marksOf(const Axis& axis, Range shown, int wanted)
{
    std::vector<AxisMark> marks;
    if (axis.kind == Axis::Kind::Names) {
        for (int k = 0; k < axis.names.size(); ++k) {
            if (k >= shown.first && k <= shown.second) {
                marks.push_back({static_cast<double>(k), axis.names[k]});
            }
        }
        return marks;
    }
    if (!(shown.second > shown.first) || wanted < 1) {
        return marks;
    }
    if (axis.kind == Axis::Kind::Date) {
        return dateMarks(shown, wanted);
    }
    const std::vector<double> at = axisMarks(shown.first, shown.second, wanted);
    const double step = at.size() > 1 ? at[1] - at[0] : shown.second - shown.first;
    for (const double value : at) {
        marks.push_back({value, numberText(value, step, axis.grouped)});
    }
    return marks;
}

QString
valueText(const Axis& axis, double value, Range shown)
{
    if (axis.kind == Axis::Kind::Date) {
        return dateText(value, shown.second - shown.first < 60.0e3 ? "MMM d, yyyy, HH:mm:ss.zzz" : "MMM d, yyyy, HH:mm:ss");
    }
    if (axis.kind == Axis::Kind::Names) {
        return axis.names.value(static_cast<qsizetype>(std::llround(value)));
    }
    if (!std::isfinite(value)) {
        return QStringLiteral("–");
    }
    // Four digits below the range's own size, and no zeros that say nothing.
    const double span = std::max(shown.second - shown.first, 1.0e-12);
    const int decimals = std::clamp(4 - static_cast<int>(std::floor(std::log10(span))), 0, 12);
    QString text = numbers().toString(value, 'f', decimals);
    if (text.contains(u'.')) {
        while (text.endsWith(u'0')) {
            text.chop(1);
        }
        if (text.endsWith(u'.')) {
            text.chop(1);
        }
    }
    if (!axis.grouped) {
        text.remove(u',');
    }
    return text.replace(u'-', QStringLiteral("−"));
}

QString
hoverTextOf(const Figure& figure, const Trace& trace, std::size_t k, Range x, Range y)
{
    if (trace.hoverText.isEmpty()) {
        return valueText(figure.y, trace.y[k], y);
    }
    static const QRegularExpression field(QStringLiteral("%\\{(\\w+)(?::([^}]*))?\\}"));
    static const QRegularExpression extra(QStringLiteral("<extra>.*</extra>"));
    QString text = trace.hoverText;
    text.remove(extra);
    QString out;
    qsizetype end = 0;
    for (const auto& match : field.globalMatch(text)) {
        out += text.sliced(end, match.capturedStart() - end);
        end = match.capturedEnd();
        const QString name = match.captured(1);
        const QString format = match.captured(2);
        const Axis& axis = name == u"x" ? figure.x : figure.y;
        const double value = name == u"x"   ? trace.x[k]
                             : name == u"y" ? trace.y[k]
                             : k < trace.custom.size() ? trace.custom[k]
                                                       : std::numeric_limits<double>::quiet_NaN();
        const bool named = name != u"customdata" && axis.kind != Axis::Kind::Number;
        out += named || (format.isEmpty() && name != u"customdata") ? valueText(axis, value, name == u"x" ? x : y)
                                                                     : formatted(value, format);
    }
    return plain(out + text.sliced(end));
}

std::size_t
nearestPoint(const Trace& trace, double x)
{
    std::size_t best = trace.x.size();
    double distance = kInfinity;
    const auto look = [&](std::size_t k) {
        const double away = std::abs(trace.x[k] - x);
        if (away < distance && std::isfinite(trace.y[k])) {
            distance = away;
            best = k;
        }
    };
    if (!trace.rising) {
        for (std::size_t k = 0; k < trace.x.size(); ++k) {
            look(k);
        }
        return best;
    }
    const auto here = static_cast<std::size_t>(std::lower_bound(trace.x.begin(), trace.x.end(), x) - trace.x.begin());
    // Outwards from the place, past the gaps.
    for (std::size_t k = here; k < trace.x.size() && best == trace.x.size(); ++k) {
        look(k);
    }
    for (std::size_t k = here; k > 0; --k) {
        look(k - 1);
        if (std::isfinite(trace.y[k - 1])) {
            break;
        }
    }
    return best;
}

} // namespace sms
