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

#include "figure_grid.h"

#include <QBuffer>
#include <QFontMetricsF>
#include <QImage>
#include <QPainter>
#include <QSvgGenerator>

#include <algorithm>

namespace sms {

namespace {

constexpr int kSpace = 4;             // [px] between two cells
constexpr int kBorder = 2;            // [px] around the grid
// The footer as on the web page's pictures (results_widget.py), so that a picture has the same size from both.
constexpr double kFooterText = 10.0;  // [px]
constexpr double kFooterLine = 14.0;  // [px]
constexpr double kFooterRoom = 12.0;  // [px] left of the lines and below them
constexpr double kPictureScale = 2.0; // pixels of a picture for each of the plot's

} // namespace

FigureGrid::FigureGrid(QWidget* parent)
  : QWidget(parent)
{
    setObjectName(QStringLiteral("FigureGrid"));
}

FigureView*
FigureGrid::view(int index) const
{
    return index >= 0 && index < count() ? views_[static_cast<std::size_t>(index)] : nullptr;
}

void
FigureGrid::setCells(int count, int columns)
{
    columns_ = std::max(1, columns);
    while (this->count() > std::max(0, count)) {
        views_.back()->hide();
        views_.back()->deleteLater();
        views_.pop_back();
        linked_.pop_back();
    }
    while (this->count() < count) {
        auto* view = new FigureView(this);
        const int index = this->count();
        views_.push_back(view);
        linked_.push_back(true);
        view->setLineageShown(lineage_);
        connect(view, &FigureView::hovered, this, [this, index](double x) { emit hovered(index, x); });
        connect(view, &FigureView::clicked, this, [this, index](double x) { emit clicked(index, x); });
        connect(view, &FigureView::selected, this, [this, index] { emit selected(index); });
        connect(view, &FigureView::lineageAsked, this, [this, index] { emit lineageAsked(index); });
        connect(view, &FigureView::xZoomed, this, [this, index](std::optional<Range> range) {
            if (!linked_[static_cast<std::size_t>(index)]) {
                return;
            }
            for (std::size_t k = 0; k < views_.size(); ++k) {
                if (static_cast<int>(k) != index && linked_[k]) {
                    views_[k]->showX(range);
                }
            }
        });
        view->show();
    }
    place();
    frame();
}

void
FigureGrid::setFigure(int index, Figure figure, bool linked)
{
    if (FigureView* shown = view(index)) {
        linked_[static_cast<std::size_t>(index)] = linked;
        shown->setCursorColour(accent_);
        shown->setFigure(std::move(figure));
    }
}

void
FigureGrid::setSelected(int index)
{
    selected_ = index;
    frame();
}

void
FigureGrid::setColours(const QColor& surface, const QColor& border, const QColor& accent)
{
    surface_ = surface;
    border_ = border;
    accent_ = accent;
    for (FigureView* view : views_) {
        view->setCursorColour(accent);
    }
    frame();
    update();
}

void
FigureGrid::setLineageShown(bool shown)
{
    lineage_ = shown;
    for (FigureView* view : views_) {
        view->setLineageShown(shown);
    }
}

void
FigureGrid::frame()
{
    for (int k = 0; k < count(); ++k) {
        view(k)->setFocusFrame(count() < 2 ? QColor() : k == selected_ ? accent_ : border_);
    }
}

void
FigureGrid::place()
{
    const int number = count();
    if (number == 0) {
        return;
    }
    const int rows = (number + columns_ - 1) / columns_;
    const double wide = (width() - 2.0 * kBorder - (columns_ - 1.0) * kSpace) / columns_;
    const double high = (height() - 2.0 * kBorder - (rows - 1.0) * kSpace) / rows;
    for (int k = 0; k < number; ++k) {
        const int column = k % columns_;
        const int span = k == number - 1 ? columns_ - column : 1;
        view(k)->setGeometry(QRectF(kBorder + column * (wide + kSpace), kBorder + (k / columns_) * (high + kSpace),
                                    span * wide + (span - 1) * kSpace, high)
                               .toRect());
    }
}

void
FigureGrid::paintEvent(QPaintEvent*)
{
    if (surface_.isValid()) {
        QPainter(this).fillRect(rect(), surface_);
    }
}

void
FigureGrid::resizeEvent(QResizeEvent*)
{
    place();
}

QByteArray
FigureGrid::picture(int index, bool svg, QSize size, const QString& footer) const
{
    const FigureView* shown = view(index);
    if (shown == nullptr || size.isEmpty()) {
        return {};
    }
    QFont small(font());
    small.setPixelSize(static_cast<int>(kFooterText));
    const QStringList lines = footer.isEmpty() ? QStringList() : footer.split(u'\n');
    const double band = lines.isEmpty() ? 0.0 : kFooterLine * static_cast<double>(lines.size()) + kFooterRoom;
    const QSizeF whole(size.width(), size.height() + band);
    const auto draw = [&](QPainter& painter, double scale) {
        painter.setFont(font());
        drawFigure(painter, shown->figure(), shown->shown(), QSizeF(size), scale);
        painter.setFont(small);
        painter.setPen(shown->figure().text);
        for (qsizetype k = 0; k < lines.size(); ++k) {
            const double top = size.height() + kFooterLine * static_cast<double>(k);
            painter.drawText(QRectF(kFooterRoom, top, whole.width() - 2.0 * kFooterRoom, kFooterLine),
                             Qt::AlignLeft | Qt::AlignVCenter | Qt::TextDontClip, lines[k]);
        }
    };
    QByteArray bytes;
    QBuffer buffer(&bytes);
    buffer.open(QIODevice::WriteOnly);
    if (svg) {
        QSvgGenerator generator;
        generator.setOutputDevice(&buffer);
        generator.setResolution(96); // CSS pixels to an inch, so that the picture has the plot's size
        generator.setSize(whole.toSize());
        generator.setViewBox(QRectF({0.0, 0.0}, whole));
        generator.setTitle(shown->figure().title);
        QPainter painter(&generator);
        draw(painter, kPictureScale);
        painter.end();
        return bytes.sliced(std::max<qsizetype>(0, bytes.indexOf("<svg"))); // without the XML header, as before
    }
    QImage image((whole * kPictureScale).toSize(), QImage::Format_ARGB32_Premultiplied);
    image.setDevicePixelRatio(kPictureScale);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    draw(painter, kPictureScale);
    painter.end();
    image.save(&buffer, "PNG");
    return bytes;
}

} // namespace sms
