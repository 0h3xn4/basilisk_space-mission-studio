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

// Several figures in a grid: linked time axes, one time cursor, one selected figure.

#pragma once

#include "figure_view.h"

#include <QByteArray>

namespace sms {

class FigureGrid : public QWidget
{
    Q_OBJECT

  public:
    explicit FigureGrid(QWidget* parent = nullptr);

    /// Shows `count` figures in `columns` columns; the last one takes the cells that are left in its row.
    void setCells(int count, int columns);
    int count() const { return static_cast<int>(views_.size()); }
    FigureView* view(int index) const;
    void setFigure(int index, Figure figure, bool linked);
    void setSelected(int index);
    /// The ground, a cell's border, and the accent of the selected cell and the cursor.
    void setColours(const QColor& surface, const QColor& border, const QColor& accent);
    void setLineageShown(bool shown);

    /// The figure as it is shown, as a PNG of twice `size` or an SVG text, with `footer` lines under it.
    QByteArray picture(int index, bool svg, QSize size, const QString& footer) const;

    QSize sizeHint() const override { return {800, 500}; }

  signals:
    void hovered(int index, double x); ///< NaN: the pointer left the plot
    void clicked(int index, double x);
    void selected(int index);
    void lineageAsked(int index);

  protected:
    void paintEvent(QPaintEvent* event) override;
    void resizeEvent(QResizeEvent* event) override;

  private:
    void place();
    void frame();

    std::vector<FigureView*> views_;
    std::vector<bool> linked_;
    int columns_ = 1;
    int selected_ = 0;
    QColor surface_;
    QColor border_;
    QColor accent_ = Qt::blue;
    bool lineage_ = false;
};

} // namespace sms
