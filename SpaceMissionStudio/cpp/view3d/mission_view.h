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
//
// The 3D view of a run as a widget: the picture of the drawing thread, the mouse, and over it the time, the names
// and the stations' signs.

#pragma once

#include "mission_scene.h"
#include "scene_widget.h"

#include <deque>

namespace sms {

class MissionView : public SceneWidget
{
  public:
    /// `pictures`: the folder with the Earth's and the stars' pictures.
    explicit MissionView(const QString& pictures, QWidget* parent = nullptr);
    ~MissionView() override;

    void load(MissionData data, bool keepCamera);
    void append(const QJsonObject& more, bool follow);
    void setStyle(const QJsonObject& spec);
    void setFrame(int frame);
    void setView(const ViewChoice& view);
    void resetView();
    void setCamera(const Vec3& position);
    bool setToggle(const QString& name, bool on);
    void setTemperatures(const QJsonObject& spec);
    void setPlayback(const QString& speed, bool playing);
    void setLive(bool on);
    /// Frame `frame` drawn now, without the time and the names; null where nothing can be drawn.
    QImage snapshot(int frame);
    QJsonObject state() const;

  protected:
    void paintEvent(QPaintEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;
    void mouseDoubleClickEvent(QMouseEvent* event) override;
    void wheelEvent(QWheelEvent* event) override;
    bool ready() const override { return styled_ && scene_.loaded(); }
    Scene build() override;
    void arrived(std::uint64_t number) override;

  private:
    /// The words and signs over the picture, as they were when it was asked for.
    struct Overlay
    {
        std::uint64_t number = 0;
        std::vector<Label> labels;
        QString time;
        QString craft;
        bool live = false;
    };
    struct Look
    {
        QColor panel, border, text, muted, live;
        QString font, mono;
        int small = 12, caption = 11, gap = 4, corner = 6, cornerSmall = 4;
    };

    void paintTime(QPainter& painter) const;
    void paintLabel(QPainter& painter, const Label& label) const;
    void paintPanel(QPainter& painter, const QRectF& box, int corner) const;
    QString timeText() const;
    QString craftText() const;

    MissionScene scene_;
    Look look_;
    QString pictures_;
    std::deque<Overlay> asked_; ///< of the pictures not here yet
    Overlay shown_;
    bool styled_ = false;
    QString speed_;
    bool playing_ = false;
    bool live_ = false;
    QPointF pointer_;
    Qt::MouseButton held_ = Qt::NoButton;
};

} // namespace sms
