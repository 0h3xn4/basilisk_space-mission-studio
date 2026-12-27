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
// The figure of a spacecraft's model or of a temperature map: Plotly's description of it, as gui/native_model_view.py
// hands it over, as shapes to draw, words over the picture and things the pointer finds. No widget is needed.

#pragma once

#include "scene.h"

#include <QJsonObject>
#include <QPointF>
#include <QSizeF>
#include <QStringList>

#include <optional>
#include <span>

class QFont;
class QPainter;

namespace sms {

/// One trace: triangles, or lines, markers and words at its points.
struct ModelTrace
{
    QString name;
    QString part;               ///< a click names this part of the spacecraft
    QStringList works;          ///< a click on point k does works[k], or the only one: "move +x"
    bool elements = false;      ///< a click names the corner clicked
    std::vector<float> points;  ///< x, y, z in the view's units; not a number: a gap in a line
    std::vector<double> own;    ///< x, y, z as the figure gives them, where `hover` names them
    std::vector<double> custom; ///< %{customdata} of each point
    std::vector<std::uint32_t> triangles;
    QStringList texts;
    std::vector<std::uint32_t> text; ///< which of `texts` a point has; empty: the first
    QString hover;                   ///< the words under the pointer, as Plotly's: %{text} is the point's own
    bool hovers = false;
    bool lines = false;
    bool markers = false;
    bool words = false;
    bool wordsBelow = false; ///< to the left and below their point, not over it
    bool inLegend = false;
    bool hidden = false; ///< by a click in the legend
    bool dashed = false;
    Dot dot = Dot::Disc;
    QColor colour, markerColour;
    double width = 1.0; ///< [px]
    double opacity = 1.0;
    std::vector<double> sizes{ 6.0 }; ///< [px] of each marker, or of all
    QColor ink;                       ///< of the words
    std::vector<Item> items;          ///< how it is drawn
    Vec3 middle;

    std::size_t
    count() const
    {
        return points.size() / 3;
    }
    Vec3
    point(std::size_t k) const
    {
        return { points[3 * k], points[3 * k + 1], points[3 * k + 2] };
    }
    double
    size(std::size_t k) const
    {
        return sizes[std::min(k, sizes.size() - 1)];
    }
    QString textOf(std::size_t k) const;
};

/// A label beside a point of the model, with a line to it.
struct ModelNote
{
    Vec3 at;
    QString text;
    QPointF offset; ///< [px] from the point to the label's middle
    QColor border;
};

struct ColourBar
{
    QString title;
    std::vector<std::pair<double, QColor>> stops; ///< from the lower end, 0 to 1
    std::vector<std::pair<double, QString>> marks;
    double length = 1.0; ///< of the height
    bool left = false;
};

/// One axis of the box around the model.
struct ModelAxis
{
    QString title;
    std::vector<std::pair<double, QString>> marks; ///< where, in the view's units
};

/// What the pointer is on.
struct Pointed
{
    std::size_t trace = 0;
    std::size_t point = 0; ///< the nearest corner, marker or end of a line
    double away = 0.0;     ///< from the camera
};

/// Where `point` is in a picture of `size`; no value behind the camera.
std::optional<QPointF> project(const Vec3& point, QSizeF size, const Camera& camera);

class ModelFigure
{
  public:
    ModelFigure() = default;
    /// `spec`: see described() in native_model_view.py; each array in it is `{"array": k}`, a number of `arrays`. Its
    /// shapes have the numbers after `lastShape`.
    ModelFigure(const QJsonObject& spec, const std::vector<std::span<const double>>& arrays, int lastShape);

    const std::vector<ModelTrace>&
    traces() const
    {
        return traces_;
    }
    QColor
    background() const
    {
        return background_;
    }
    QColor
    ink() const
    {
        return muted_;
    }
    double
    top() const
    {
        return top_;
    } ///< [px] over the picture for the title and the legend
    double
    bottom() const
    {
        return bottom_;
    } ///< [px] under the picture for the caption
    const QString&
    revision() const
    {
        return revision_;
    }
    /// The camera the figure asks for.
    const Camera&
    camera() const
    {
        return camera_;
    }
    int
    firstShape() const
    {
        return first_;
    }
    int
    lastShape() const
    {
        return shape_;
    }

    /// The shapes, once.
    std::vector<Change>
    changes()
    {
        return std::exchange(changes_, {});
    }
    /// In the order they are drawn, seen by `camera`, `ratio` pixels to each of the screen.
    std::vector<Item> items(const Camera& camera, double ratio) const;

    std::optional<Pointed> at(QPointF pointer, QSizeF size, const Camera& camera) const;
    QString hoverText(const Pointed& pointed) const;
    /// Hide in this figure what is hidden in `before`.
    void hideAs(const ModelFigure& before);
    /// Show or hide the trace.
    void
    toggle(std::size_t trace)
    {
        traces_[trace].hidden = !traces_[trace].hidden;
    }
    /// The trace whose entry in the legend is at `at`, in a view `wide` pixels wide.
    std::optional<std::size_t> legendAt(QPointF at, double wide, const QFont& font) const;
    /// The title and the legend, over the picture.
    void paintHead(QPainter& painter, double wide) const;
    /// Everything over the picture but what belongs to the pointer.
    void paintWords(QPainter& painter, QSizeF size, const Camera& camera) const;
    void paintHover(QPainter& painter, QSizeF size, QPointF pointer, const QString& text) const;

    QJsonObject state() const;

  private:
    using Arrays = std::vector<std::span<const double>>;
    Vec3
    inView(const Vec3& v) const
    {
        return (v - centre_) * (1.0 / scale_);
    }
    void measure(const QJsonArray& traces, const Arrays& arrays);
    void readTrace(const QJsonObject& spec, const Arrays& arrays);
    void readBar(const QJsonObject& spec);
    void makeAxes(const QJsonObject& spec);
    int add(Strokes strokes);
    int add(Part part, std::vector<float> values, std::vector<std::uint32_t> triangles = {});
    std::vector<std::pair<std::size_t, QRectF>> legend(double wide, const QFont& font) const;
    void paintAxes(QPainter& painter, QSizeF size, const Camera& camera) const;
    void paintNotes(QPainter& painter, QSizeF size, const Camera& camera) const;
    void paintBar(QPainter& painter, QSizeF size) const;
    /// The sides of the box farther from the camera, x, y and z: 0 the low one, 1 the high one.
    static std::array<std::size_t, 3> farSides(const Camera& camera);

    std::vector<ModelTrace> traces_;
    std::vector<ModelNote> notes_;
    std::vector<ModelAxis> axes_;               ///< x, y and z, or none
    std::array<std::array<int, 2>, 3> walls_{}; ///< the shapes of the box's sides across x, y, z: low and high
    std::optional<ColourBar> bar_;
    std::vector<Change> changes_;
    int first_ = 0;
    int shape_ = 0;
    Vec3 low_, high_; ///< the box in the model's units
    Vec3 centre_;
    double scale_ = 1.0;
    Camera camera_;
    QString revision_;
    QString caption_;
    QColor background_, ink_, muted_, raised_, border_;
    double top_ = 0.0, bottom_ = 0.0;
    QString title_;
    int titleSize_ = 0; ///< [px]
};

} // namespace sms
