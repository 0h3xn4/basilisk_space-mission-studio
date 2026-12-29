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
// What the 3D views draw: shapes (points in space, kept by the renderer until they are dropped) and, for each
// picture, a list of items that say where and how a shape is drawn. Plain data, made in the window's thread and
// handed to the thread that draws (decision CPP-9).

#pragma once

#include "camera.h"
#include "maths.h"

#include <QColor>
#include <QImage>
#include <QSize>
#include <QString>

#include <array>
#include <cstdint>
#include <memory>
#include <vector>

namespace sms {

/// The numbers a shape has for each of its points.
enum class Part : std::uint8_t
{
    Position,  ///< x, y, z [km]
    Remainder, ///< what single precision cut off Position: millimetres at the Moon's distance
    Normal,
    Colour,  ///< linear light, 0 to 1
    Texture, ///< u, v
    Along,   ///< the way along a line, for dashes [km]
};
constexpr std::size_t kParts = 6;
constexpr std::array<int, kParts> kPartSize{ 3, 3, 3, 3, 2, 1 };

/// New numbers for a shape, from its value `first` on. The shape is made by its first change.
struct Change
{
    int shape = 0;
    Part part = Part::Position;
    std::size_t first = 0;
    std::vector<float> values;
    std::vector<std::uint32_t> triangles; ///< the shape's corners, where its points are not in order already
};

enum class Shade : std::uint8_t
{
    Matt,   ///< lit by the Sun: a planet
    Shiny,  ///< lit, with a highlight: a spacecraft
    Plain,  ///< its colour as it is: lines, cones
    Sky,    ///< behind everything, around the camera
    Rim,    ///< the glow of an atmosphere around the outline of a body
    Glow,   ///< a soft disc of a size on the screen: the Sun
    Dots,   ///< points of a size on the screen
    Facet,  ///< flat triangles, lit as `Item::lighting` says
    Stroke, ///< lines of a width on the screen, made by strokes()
    Wide,   ///< Form::Line or Form::Loop as they are, in a width on the screen
};
constexpr std::size_t kShades = 10;

enum class Form : std::uint8_t
{
    Triangles,
    Edges, ///< the triangles' edges
    Line,
    Loop,
    Points,
};

enum class Picture : std::uint8_t
{
    None,
    Body,
    Stars,
};

/// The shape of a marker, by the number the shader knows.
enum class Dot
{
    Disc,
    Diamond,
    Ring,
    Cross,
};

struct Item
{
    int shape = 0;
    Shade shade = Shade::Plain;
    Form form = Form::Triangles;
    Place place;
    std::array<float, 4> colour{ 1.0F, 1.0F, 1.0F, 1.0F }; ///< linear light and opacity
    Picture picture = Picture::None;
    bool ownColours = false; ///< Part::Colour instead of `colour`
    bool solid = true;       ///< hides what is behind it
    double sizePx = 1.0;     ///< of Glow, Dots, Stroke and Wide
    double sunlight = 1.0;   ///< of Shiny: the part of the Sun's light that reaches it, 0 in an umbra
    Vec3 lighting;           ///< of Facet: everywhere, where the light falls, and in the highlight
    Dot dot = Dot::Disc;     ///< of Dots
    double dash = 0.0;       ///< [km] and the gap after it; 0: a whole line
    double gap = 0.0;
    double before = 0.0;     ///< of Wide: this part of its distance nearer than it is, or the ground hides a line on it
    int first = 0;
    int count = -1; ///< points, or -1 for all
    int layer = 0;  ///< 1 to 255: items of one number colour each place once, however often they cover it; 0: each time
};

struct Scene
{
    std::vector<Change> changes;
    std::vector<int> dropped;
    std::vector<Item> items; ///< in the order they are drawn
    Camera camera;
    Vec3 origin; ///< the camera's zero, in the items' space
    Vec3 light{ 1.0, 0.0, 0.0 };
    QColor background;
    QString bodyPicture; ///< files
    QString starsPicture;
    QString bodySquares; ///< the folder with the body's picture close up (globe.h); empty or missing: only bodyPicture
    double bodyRadius = 0.0; ///< [km] at the equator
    double bodyFlattening = 0.0;
    bool reduced = false; ///< fewer and coarser squares
    QSize pixels;
    int samples = 0; ///< for smooth edges; 0: none
    std::uint64_t number = 0;
};

/// Lines as triangles for Shade::Stroke, a Part each: every piece has its two ends, the other end at each, and the side.
struct Strokes
{
    std::vector<float> position, normal, colour, texture, along;
    std::vector<std::uint32_t> triangles;
    void line(const Vec3& from, const Vec3& to, double way, const std::array<float, 4>& tint);
};

/// sRGB, as colours are written, to linear light, as light adds up.
std::array<float, 4> linear(const QColor& colour, double opacity = 1.0);

} // namespace sms
