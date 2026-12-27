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
// SceneWidget: a window's part that shows a scene drawn by a SceneThread. It asks for the next picture when something
// changed and the last one is there, and takes fewer pixels when the pictures take too long. What the scene is, and
// what is painted over its picture, is for the classes made from it.

#pragma once

#include "scene_thread.h"

#include <QWidget>

namespace sms {

class SceneWidget : public QWidget
{
  public:
    /// `processorReduced`: reduced quality from the start where the processor draws, not after slow frames.
    SceneWidget(bool processorReduced, QWidget* parent);
    ~SceneWidget() override;

    void setReduced(bool on);
    /// Whether the view may choose reduced quality by itself, and from which time of a frame on.
    void configure(bool automatic, double reduceAboveMs);

    /// Called when the view chose reduced quality: true for a processor that draws, false for slow frames.
    std::function<void(bool software)> onReduced;

  protected:
    void resizeEvent(QResizeEvent* event) override;
    void showEvent(QShowEvent* event) override;

    /// Whether there is something to draw.
    virtual bool ready() const = 0;
    virtual Scene build() = 0;
    /// The picture of scene `number` is in picture().
    virtual void arrived(std::uint64_t number) = 0;

    /// Something is not as in the picture any more.
    void change();
    /// The scene drawn now, waited for; null where nothing can be drawn.
    QImage drawNow();
    /// How many pixels a `size` of the window takes.
    QSize pixels(QSizeF size) const;
    double ratio() const { return reduced_ ? 1.0 : devicePixelRatioF(); }
    int samples() const;
    /// The picture in `box`, or the reason why there is none.
    void paintPicture(QPainter& painter, const QRectF& box, const QColor& ink) const;
    /// What drew, how fast and how well.
    QJsonObject quality() const;

    bool canDraw() const { return thread_ != nullptr; }
    bool software() const { return software_; }
    bool reduced() const { return reduced_; }
    bool waiting() const { return waiting_ || changed_; }
    const Drawn& last() const { return last_; }
    void timeAgain() { times_.clear(); }

  private:
    void ask();
    void drawn(const Drawn& picture);
    void watch(double tookMs);

    std::unique_ptr<SceneThread> thread_;
    QString why_; ///< nothing can be drawn
    QImage picture_;
    Drawn last_;
    bool changed_ = false;
    bool waiting_ = false; ///< for a picture
    bool planned_ = false;
    bool software_ = false;
    bool reduced_ = false;
    bool automatic_ = true;
    bool autoReduced_ = false;
    double reduceAboveMs_ = 50.0;
    std::vector<double> times_; ///< [ms] of the last frames in full quality
};

} // namespace sms
