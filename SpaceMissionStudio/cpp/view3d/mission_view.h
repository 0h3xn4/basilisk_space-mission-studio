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

#include "craft_values.h"
#include "mission_scene.h"
#include "scene_widget.h"

#include <deque>
#include <functional>
#include <optional>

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
    /// `orbitValues`, `attitudeValues` and `systemsValues` show the sections of values, `orbitDetails`,
    /// `attitudeDetails` and `systemsDetails` open them; the other names are the scene's.
    bool setToggle(const QString& name, bool on);
    /// Called when a click opened or closed a section: its switch.
    std::function<void(const QString& name, bool on)> onDetails;
    /// Which spacecraft the values are of, until another one is followed, and what its attitude is measured from
    /// (referenceNamed()).
    void setValues(int craft, const QString& reference);
    void setTemperatures(const QJsonObject& spec);
    void setTargets(const QJsonObject& spec);
    void setPlayback(const QString& speed, bool playing);
    void setLive(bool on);
    /// Frame `frame` drawn now, without the time and the names; null where nothing can be drawn.
    QImage snapshot(int frame);
    QJsonObject state() const;

  protected:
    bool event(QEvent* event) override;
    void paintEvent(QPaintEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseReleaseEvent(QMouseEvent* event) override;
    void mouseDoubleClickEvent(QMouseEvent* event) override;
    void leaveEvent(QEvent* event) override;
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
        std::size_t valuesOf = 0; ///< the spacecraft the sheets are about
        std::vector<ValueSheet> sheets;
    };
    /// A section's place in the view and its columns.
    struct SheetPlace
    {
        QRectF box;
        double names = 0.0, values = 0.0;
        bool open = false;  ///< closed all the same where the view has no room for all of it
        bool under = false; ///< the section before, on the same card
    };
    struct Look
    {
        QColor panel, border, text, muted, live;
        QString font, mono;
        int small = 12, caption = 11, gap = 4, corner = 6, cornerSmall = 4;
    };

    /// `atLeast`: the width of the card below, so that both have one edge.
    void paintTime(QPainter& painter, const QString& text, double atLeast) const;
    void paintSheets(QPainter& painter, const std::vector<SheetPlace>& at) const;
    void paintSheet(QPainter& painter, const ValueSheet& sheet, const SheetPlace& place, bool lit) const;
    double sheetHeight(const ValueSheet& sheet, bool open, bool first) const;
    /// The section at `at` that a click opens or closes; -1 for none.
    int sheetAt(const QPointF& at) const;
    void light(int sheet);
    void paintLabel(QPainter& painter, const Label& label) const;
    void paintPanel(QPainter& painter, const QRectF& box, int corner) const;
    QString timeText() const;
    QString craftText() const;
    std::vector<ValueSheet> valueSheets() const;
    std::size_t valuesCraft() const;
    /// Where the sections go: under the time, on one card; beside it where the view is too low for all of them.
    /// One that has no room open is closed, and one that has no room at all is left out.
    std::vector<SheetPlace> places(const Overlay& over) const;
    /// The time, and the followed spacecraft's altitude and speed where no sheet has them.
    QString hud(const Overlay& over, bool orbitShown) const;
    QFont words(int weight) const;
    QFont digits() const;
    /// The room at the left of the words, for the dot and the chevrons.
    double gutter() const { return 4.0 * look_.gap; }
    double lineHeight() const { return look_.small + 2.0 * look_.gap; }
    double rowHeight() const { return look_.small + 1.5 * look_.gap; }

    MissionScene scene_;
    Look look_;
    QString pictures_;
    std::deque<Overlay> asked_; ///< of the pictures not here yet
    Overlay shown_;
    bool styled_ = false;
    QString speed_;
    bool playing_ = false;
    bool live_ = false;
    bool orbitValues_ = false;
    bool attitudeValues_ = false;
    bool systemsValues_ = false;
    bool orbitDetails_ = false;
    bool attitudeDetails_ = false;
    bool systemsDetails_ = false;
    int lit_ = -1; ///< the section under the pointer
    std::optional<QPointF> pressed_; ///< on a section, and not moved since
    std::size_t valuesOf_ = 0;
    Reference reference_ = Reference::Inertial;
    QPointF pointer_;
    Qt::MouseButton held_ = Qt::NoButton;
};

} // namespace sms
