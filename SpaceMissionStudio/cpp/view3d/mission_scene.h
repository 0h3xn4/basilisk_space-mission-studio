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
// The 3D view of a run without a window: which shapes there are, where each one is at a frame, where the camera
// stands in each view, and which labels are on the screen. MissionView shows it.

#pragma once

#include "footprint.h"
#include "mission_data.h"
#include "scene.h"

#include <QHash>
#include <QJsonObject>
#include <QPointF>
#include <QStringList>

#include <optional>

namespace sms {

/// The colours and sizes of the view (spacemissionstudio/gui/theme/mission_view_style.py).
struct MissionStyle
{
    QString mode; ///< "light" or "dark"
    std::vector<QColor> crafts{QColor(Qt::white)}; ///< never empty
    std::vector<QColor> tracks{QColor(Qt::white)}; ///< each spacecraft's ground track; never empty
    std::array<QColor, 3> axes;
    QColor space, sun, plain, atmosphere, nadir, velocity, station, stationOutline, link, fieldOfView, plume;
    double coneOpacity = 0.22, pathOpacity = 0.45, ringOpacity = 0.5, ringContactOpacity = 0.95;
    double trackOpacity = 0.9, futureTrackOpacity = 0.6;
    double footprintOpacity = 0.3, stripOpacity = 0.25, beamOpacity = 0.1, footprintPx = 2.0;
    double orbitPx = 1.0, trackPx = 1.0, arrowPx = 1.0;
    double sunPx = 96.0, stationPx = 14.0, targetPx = 14.0, dashPx = 6.0, gapPx = 4.0;

    static MissionStyle read(const QJsonObject& spec);
};

/// A name on the picture.
struct Label
{
    enum class Kind : std::uint8_t
    {
        Craft,
        Station,
        Moon,
        Planet,
        Target,
    };
    Kind kind = Kind::Craft;
    QString text;
    std::size_t index = 0; ///< the spacecraft, the station or the planet
    QPointF at;            ///< parts of the picture, 0 to 1 from the top left corner
    bool shown = false;    ///< the name
    bool glyph = false;    ///< a station's or a target's sign, which stays without its name
    bool contact = false;  ///< the station sees a spacecraft; a camera sees the target
    bool covered = false;  ///< a camera has seen the target
    bool picked = false;   ///< the target that the user looks at
};

/// Which view: around the body, with a spacecraft, from it, or around the Sun.
struct ViewChoice
{
    enum class Mode : std::uint8_t
    {
        Orbit,
        Earth,
        Follow,
        Instrument,
        Orrery,
    };
    Mode mode = Mode::Orbit;
    std::size_t craft = 0;
    int item = -1; ///< an instrument, or -1: along `axis`
    Vec3 axis{1.0, 0.0, 0.0};
    QJsonObject asked; ///< as it came, for `state()`

    static ViewChoice read(const QJsonObject& spec);
    bool atCraft() const { return mode == Mode::Follow || mode == Mode::Instrument; }
};

class MissionScene
{
  public:
    MissionScene();

    /// Shows another run (or the same one again, and then `keepCamera`).
    void load(MissionData data, bool keepCamera);
    void append(const QJsonObject& more);
    void setStyle(const MissionStyle& style) { style_ = style; }
    void setFrame(std::size_t frame);
    void setView(const ViewChoice& view);
    void resetView();
    /// Puts the camera at `position` [km], still looking at its target.
    void setCamera(const Vec3& position) { camera_.position = position; }
    bool setToggle(const QString& name, bool on);
    /// A thermal case's colours on a spacecraft's parts, or its elements in place of the model (null: the model's own).
    bool setTemperatures(const QJsonObject& spec);
    /// The targets on the ground, and when a camera has each in view (null: none).
    void setTargets(const QJsonObject& spec);

    /// What to draw now, with everything that changed since the last call. `ratio`: pixels per unit of the screen.
    Scene scene(QSize size, double ratio, bool reduced);
    /// After scene(): the labels of that picture.
    const std::vector<Label>& labels() const { return labels_; }

    const MissionData& data() const { return data_; }
    const MissionStyle& style() const { return style_; }
    const ViewChoice& view() const { return view_; }
    std::size_t frame() const { return frame_; }
    bool loaded() const { return !data_.times.empty(); }
    bool toggle(const QString& name) const { return toggles_.value(name); }
    Camera& camera() { return camera_; }
    /// What is drawn, by the names the web page had for it: for the tests.
    QJsonObject state() const;

  private:
    struct Cone
    {
        int shape = 0;
        int item = 0;
        bool plume = false;
        bool sunSensor = false; ///< the field of view of one
        /// The switch that shows it.
        const char* toggle() const { return sunSensor ? "sunSensors" : "cones"; }
    };
    /// Elements of a meshed thermal case, drawn in place of a spacecraft's model.
    struct Elements
    {
        int shape = 0;
        std::vector<int> column; ///< of each triangle
        QByteArray bands;        ///< per sample and column, an entry of `palette`
        std::vector<std::array<float, 4>> palette;
        std::vector<double> samples; ///< per frame
        std::size_t columns = 0;
        long painted = -1;
        std::vector<float> firstColour;
    };
    /// One look's outline on the ground, and the strip it has covered.
    struct Ground
    {
        struct Piece
        {
            int shape = 0;
            std::size_t first = 0; ///< of all the strip's corners
            std::size_t count = 0;
        };
        std::size_t craft = 0, look = 0;
        int outline = 0, area = 0, tail = 0, beam = 0;
        GroundStrip strip;
        std::vector<Piece> pieces;
        std::vector<Vec3> edge; ///< the outline at the frame drawn, for state()
        std::size_t drawn = 0;  ///< the strip's corners drawn
    };
    struct Craft
    {
        int model = 0, path = 0, flight = 0, track = 0;
        std::vector<Cone> cones;
        std::vector<std::pair<int, int>> fixed; ///< the triangles that nothing moves
        std::vector<int> trackPoint;            ///< the vertex of each track point
        Vec3 lastTrack;                         ///< the direction of the last one
        double trackLength = 0.0;
        std::size_t pathSent = 0, flightSent = 0, trackSent = 0;
        std::pair<int, int> trackSplit{0, 0};
        std::vector<std::pair<double, double>> turned; ///< the drives' angles [deg]
        std::optional<Elements> elements;
        long painted = -1; ///< the frame of the temperatures on the model; -1: its own colours
        std::vector<float> firstColour; ///< of the model's first corner, as it was last sent
    };
    struct Ring
    {
        int shape = 0;
        double angle = -1.0; ///< [deg] as it was made
        bool visible = false;
        bool contact = false;
    };
    struct Link
    {
        int shape = 0;
        bool visible = false;
    };
    struct Target
    {
        struct View
        {
            double start = 0.0, end = 0.0; ///< [s]
        };
        Vec3 at; ///< [km] body-fixed
        QString name;
        int shape = 0; ///< a polygon's edge, or 0
        bool picked = false;
        std::vector<View> views; ///< by their start
    };
    struct Temperatures
    {
        std::size_t craft = 0;
        QString name;
        std::vector<int> node; ///< of each triangle, -1: none
        std::vector<std::vector<double>> colours;
        std::array<float, 4> none{};
    };

    int newShape() { return ++lastShape_; }
    void put(int shape, Part part, std::vector<float> values, std::size_t first = 0);
    void putPoints(int shape, const std::vector<Vec3>& points, std::size_t first = 0);
    int addSphere(double radius, double flattening, int rows, int columns, bool sky);
    void addCraft(const CraftData& data);
    void grow();
    void growTrack(Craft& craft, const CraftData& data);
    void paint(std::size_t n);
    void paintElements(Elements& elements);
    Vec3 origin() const;
    Turn bodyTurn() const;
    double rotation() const;
    double craftScale(const CraftData& craft) const;
    Vec3 stationPlace(const StationData& station) const;
    void placeInstrument();
    void drawBody(Scene& scene, bool reduced, const Vec3& light);
    void drawCraft(Scene& scene, std::size_t n, std::vector<Item>& clear);
    void drawGround(std::vector<Item>& clear);
    void growStrip(Ground& ground);
    void drawArrow(Scene& scene, const Place& place, const Vec3& to, double length, const QColor& colour,
                   double opacity = 1.0) const;
    void drawStations(std::vector<Item>& clear);
    void drawTargets(std::vector<Item>& clear);
    void nameTargets();
    void drawOrrery(Scene& scene, std::vector<Item>& clear);
    void placeRing(Ring& ring, const StationData& station, double angle);
    void placeLabels(double aspect);
    Item line(int shape, const QColor& colour, double opacity, const Place& place = {}) const;
    Item wideLine(int shape, const QColor& colour, double opacity, double width, const Place& place = {}) const;

    MissionData data_;
    MissionStyle style_;
    ViewChoice view_;
    Camera camera_;
    std::size_t frame_ = 0;
    double lastRotation_ = 0.0;
    double kmPerPx_ = 0.0; ///< at the body's surface
    double viewHeight_ = 1.0;
    QHash<QString, bool> toggles_;
    std::optional<Temperatures> temperatures_;

    int lastShape_ = 0;
    int sky_ = 0, rim_ = 0, arrowLine_ = 0, arrowHead_ = 0, dot_ = 0;
    int body_ = 0, moon_ = 0;
    std::vector<Craft> crafts_;
    std::vector<Target> targets_;
    std::vector<Ground> grounds_;
    std::vector<Ring> rings_; ///< per station and spacecraft, as links_
    std::vector<Link> links_;
    std::vector<int> orbits_;
    std::vector<Change> changes_;
    std::vector<int> dropped_;
    std::vector<Label> labels_;
    std::uint64_t number_ = 0;
    bool reduced_ = false;
    bool rimShown_ = false;
};

} // namespace sms
