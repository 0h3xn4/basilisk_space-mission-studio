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

// One figure on the screen: drag to zoom, double-click for all of it, the values under the pointer, the time cursor,
// a legend whose entries hide and show. FigureGrid puts several of them together.

#pragma once

#include "figure.h"

#include <QPixmap>
#include <QWidget>

#include <limits>
#include <optional>

class QAbstractButton;

namespace sms {

/// What of a figure is shown.
struct Shown
{
    Range x;
    Range y;
};

/// Where the figure's axes meet, in a picture of `size`: its margins, wider where the texts of the value axis or the
/// legend need more.
QRectF plotArea(const Figure& figure, const Shown& shown, const QSizeF& size, const QFont& font);

/// Draws the figure without anything of the pointer's or the cursor's. `scale`: pixels of the picture per unit.
void drawFigure(QPainter& painter, const Figure& figure, const Shown& shown, const QSizeF& size, double scale = 1.0);

class FigureView : public QWidget
{
    Q_OBJECT

  public:
    explicit FigureView(QWidget* parent = nullptr);

    void setFigure(Figure figure);
    const Figure& figure() const { return figure_; }
    Shown shown() const;
    /// Zooms the x axis; no value: all of it.
    void showX(std::optional<Range> range);
    void showAll();
    void setCursorAt(double x); ///< NaN: none
    void setCursorColour(const QColor& colour);
    void setLineageShown(bool shown);
    void setFocusFrame(const QColor& colour); ///< invalid: none

    QSize sizeHint() const override { return {640, 360}; }
    QSize minimumSizeHint() const override { return {120, 90}; }

  signals:
    void xZoomed(std::optional<sms::Range> range); ///< by the user, not by showX
    void hovered(double x);                        ///< NaN: the pointer left the plot
    void clicked(double x);                        ///< on the plot, at the point next to the pointer
    void selected();                               ///< a click beside the lines
    void lineageAsked();

  protected:
    void paintEvent(QPaintEvent* event) override;
    void resizeEvent(QResizeEvent* event) override;
    void changeEvent(QEvent* event) override;
    void enterEvent(QEnterEvent* event) override;
    void leaveEvent(QEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;
    void mouseDoubleClickEvent(QMouseEvent* event) override;

  private:
    struct Point
    {
        std::size_t trace;
        std::size_t k;
    };
    void redraw();
    void zoomBy(double factor);
    void setRanges(std::optional<Range> x, std::optional<Range> y);
    std::vector<Point> pointsAt(QPointF at) const;
    void drawPointed(QPainter& painter) const;
    int legendEntryAt(QPointF at) const;
    void toggle(std::size_t trace, bool alone);
    void placeButtons();

    Figure figure_;
    std::optional<Range> x_; // no value: automatic
    std::optional<Range> y_;
    QPixmap drawn_;          // the figure without the pointer's texts, so that they follow the pointer at once
    double cursor_ = std::numeric_limits<double>::quiet_NaN();
    QColor cursorColour_ = Qt::blue;
    QColor frame_;
    std::vector<Point> pointed_;
    QPointF pointer_;
    std::optional<QPointF> pressed_;
    bool dragging_ = false;
    bool panning_ = false;
    bool lineage_ = false;
    Shown atPress_;
    std::vector<QAbstractButton*> buttons_;
};

} // namespace sms
