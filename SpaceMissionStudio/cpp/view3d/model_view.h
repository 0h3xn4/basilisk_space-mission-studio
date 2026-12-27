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
// The figure of a spacecraft's model or of a temperature map as a widget: drag to turn it, scroll to zoom, point at
// something to read what it is, click to pick it. For the model editor and the thermal pages (decision CPP-10).

#pragma once

#include "model_figure.h"
#include "scene_widget.h"

#include <deque>

namespace sms {

class ModelView : public SceneWidget
{
  public:
    explicit ModelView(QWidget* parent = nullptr);

    /// `spec` as ModelFigure reads it. A figure with the same revision keeps the camera the user turned to.
    void setFigure(const QJsonObject& spec, const std::vector<std::span<const double>>& arrays);
    /// The view with its words as a picture, drawn now; null where nothing can be drawn.
    QImage snapshot();
    QJsonObject state() const;

    /// What the user did, with a value of JSON: 'p' picked a part (its name), 'w' clicked what does a work ("move +x"),
    /// 'e' clicked an element (the number of a corner), 'c' moved the camera ({eye, up, center}).
    std::function<void(char what, const QJsonValue& with)> onDone;

  protected:
    void paintEvent(QPaintEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;
    void mouseDoubleClickEvent(QMouseEvent* event) override;
    void wheelEvent(QWheelEvent* event) override;
    void leaveEvent(QEvent* event) override;
    bool
    ready() const override
    {
        return figure_ != nullptr;
    }
    Scene build() override;
    void arrived(std::uint64_t number) override;

  private:
    /// What is over the picture, as it was when the picture was asked for.
    struct Asked
    {
        std::uint64_t number = 0;
        std::shared_ptr<const ModelFigure> figure;
        Camera camera;
    };

    QSizeF room() const; ///< for the picture, between the title and the caption
    QPointF
    corner() const
    {
        return { 0.0, figure_ ? figure_->top() : 0.0 };
    }                                                   ///< the picture's, at the top left
    std::optional<std::size_t> entry(QPointF at) const; ///< the trace whose entry in the legend is there
    void point(QPointF at);
    void click(QPointF at);
    void cameraMoved();
    void paint(QPainter& painter) const;

    std::shared_ptr<ModelFigure> figure_;
    std::vector<int> dropped_;
    Camera camera_;
    std::uint64_t number_ = 0;
    std::deque<Asked> asked_; ///< of the pictures not here yet
    Asked shown_;
    std::optional<Pointed> pointed_;
    QPointF pointer_, pressed_;
    Qt::MouseButton held_ = Qt::NoButton;
    bool dragged_ = false;
};

} // namespace sms
