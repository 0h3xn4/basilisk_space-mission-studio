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

// A figure as the app builds it (Plotly's description of data and layout), read into the few things the native plots
// draw: lines, markers, bands, marks of an axis, a legend, texts under the pointer. No widget is needed here.

#pragma once

#include <QColor>
#include <QJsonObject>
#include <QMarginsF>
#include <QString>
#include <QStringList>

#include <cstdint>
#include <span>
#include <utility>
#include <vector>

namespace sms {

using Range = std::pair<double, double>;

struct Trace
{
    QString name;
    QString group; ///< traces of one legend group are shown and hidden together
    std::vector<double> x;
    std::vector<double> y;
    std::vector<double> custom; ///< `customdata`: a value per point for the text under the pointer
    QString hoverText;          ///< `hovertemplate`; empty: the value alone
    bool hovers = true;
    bool lines = true;
    bool markers = false;
    bool steps = false; ///< each value holds until the next (`hv`)
    bool ticks = false; ///< markers are vertical strokes (`line-ns`), not dots
    bool inLegend = true;
    bool visible = true;
    bool rising = true; ///< x never falls, so that the part in view is found without a search through all
    QColor colour;
    QColor markerColour;
    double width = 2.0;      ///< [px]
    double markerSize = 6.0; ///< [px]
    double opacity = 1.0;
    Qt::PenStyle dash = Qt::SolidLine;
};

/// A band or a line behind the traces, over the whole height.
struct Mark
{
    bool band = true;
    double from = 0.0;
    double to = 0.0;
    QColor colour;
    double width = 1.0; ///< [px] of a line
    double opacity = 1.0;
    Qt::PenStyle dash = Qt::SolidLine;
};

struct Axis
{
    enum class Kind
    {
        Number,
        Date, ///< milliseconds since 1970, UTC
        Names ///< 0, 1, 2 ... for `names`, from the bottom up
    };
    Kind kind = Kind::Number;
    QString title;
    QStringList names;
    bool visible = true;
    bool grouped = false; ///< 12,345
    bool fixed = false;   ///< `range` was given
    Range range{0.0, 1.0};
    std::vector<double> include; ///< values an automatic range must hold
    QColor grid;
    QColor zero;
    QColor text;
    double textSize = 12.0; ///< [px]
};

struct Figure
{
    QString title;
    QString subtitle;
    double titleSize = 15.0; ///< [px]
    QColor titleColour;
    QColor subtitleColour;
    QMarginsF margin{80.0, 100.0, 80.0, 80.0}; ///< [px]
    std::vector<Trace> traces;
    std::vector<Mark> marks;
    QString note; ///< a text in the middle of an empty figure
    Axis x;
    Axis y;
    bool legend = false;
    enum class LegendPlace
    {
        Above,
        Below,
        Right
    };
    LegendPlace legendPlace = LegendPlace::Right;
    bool together = true; ///< the text under the pointer holds every trace (`x unified`)
    QColor hoverBack;
    QColor hoverBorder;
    QColor text;
};

/// `spec` is Plotly's JSON; each array in it is `{"array": k}`, a number of `arrays`.
Figure readFigure(const QJsonObject& spec, const std::vector<std::span<const double>>& arrays);

QColor readColour(const QString& css, const QColor& otherwise = {});

/// The range that holds every visible trace, with room at the ends as Plotly leaves it.
Range autoRange(const Figure& figure, bool ofX);

struct AxisMark
{
    double at;
    QString text;
};
std::vector<AxisMark> marksOf(const Axis& axis, Range shown, int wanted);

/// A value of the axis as the text under the pointer says it, with the digits that matter in the range shown.
QString valueText(const Axis& axis, double value, Range shown);

/// Plotly's hover template for point `k`: %{x:.3f}, %{y}, %{customdata:.4g}. Lines are separated by `\n`.
QString hoverTextOf(const Figure& figure, const Trace& trace, std::size_t k, Range x, Range y);

/// The point of `trace` nearest to `x`; its size when there is none with a value.
std::size_t nearestPoint(const Trace& trace, double x);

} // namespace sms
