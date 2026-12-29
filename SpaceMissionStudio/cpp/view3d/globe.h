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

// The Earth close up (decision GLB-1). Its picture is a pyramid of squares, and of these only the ones that a view
// shows are loaded, each as fine as the screen can show it. What is not there yet is drawn from the next coarser
// square, or from the picture of the whole Earth.
//
// A folder of squares holds files `*.tiles`, all numbers little endian:
//   8 bytes "SMSTILE1", uint32 pixels along a square, uint32 number of squares n,
//   n times: uint32 level, uint32 x, uint32 y, uint32 bytes, uint64 where they start in the file,
//   then the squares, each a JPEG (or any other picture that the app's Qt reads everywhere; on Windows
//   it reads no WebP), north up.
// Level L has 2^(L+1) squares from longitude -180 degrees to the east (x) and 2^L from the north pole to the south
// (y). A square that is missing says no more than the one of twice its size; what is finer is missing as well.

#pragma once

#include "gl.h"
#include "maths.h"

#include <QImage>
#include <QMutex>
#include <QSize>
#include <QString>
#include <QThreadPool>

#include <atomic>
#include <compare>
#include <cstdint>
#include <deque>
#include <functional>
#include <map>
#include <memory>
#include <set>
#include <vector>

namespace sms {

/// A square of the pyramid.
struct Tile
{
    int level = 0;
    int x = 0;
    int y = 0;
    auto operator<=>(const Tile&) const = default;
};

/// The files of a folder. Its squares are read in any thread.
class TilePack
{
  public:
    /// Null where `folder` has no squares, or files that are something else.
    static std::shared_ptr<const TilePack> open(const QString& folder);
    bool has(const Tile& tile) const { return places_.contains(tile); }
    /// Null when it cannot be read.
    QImage load(const Tile& tile) const;
    int pixels() const { return pixels_; }
    int coarsest() const { return places_.begin()->first.level; }
    int finest() const { return places_.rbegin()->first.level; }

  private:
    struct Place
    {
        int file = 0;
        std::uint32_t bytes = 0;
        std::uint64_t at = 0;
    };
    std::vector<QString> files_;
    std::map<Tile, Place> places_;
    int pixels_ = 0;
    mutable std::atomic_bool told_ = false; ///< that a square cannot be read: once is enough
};

/// From where a body is seen, in its own axes [km].
struct GlobeView
{
    Vec3 eye;
    Turn toCamera;         ///< right, up, and away from what it looks at
    double lensAcross = 1.0, lensUp = 1.0; ///< what is this far to the side at distance 1 is at the picture's edge, inverted
    double level = 0.0;    ///< with parallel rays: the distance everything is drawn at; else 0
    int high = 1;          ///< [px] of the picture
    double radius = 1.0;   ///< at the equator
    double flattening = 0.0;
};

/// A part of the surface and the square it is painted with; no `picture`: the picture of the whole body.
struct GlobePiece
{
    Tile patch;
    Tile picture{-1, 0, 0};
};

/// What to draw so that no pixel of a picture on the ground is larger than `coarsest` pixels on the screen, with at
/// most `most` squares. Where that is too few, the view is coarser everywhere alike. `whole`: the level that the
/// picture of the whole body has.
std::vector<GlobePiece> piecesFor(const GlobeView& view, const TilePack& pack, int whole, double coarsest,
                                  std::size_t most);

/// Draws a body with its squares. It belongs to the thread that draws; the squares are read in threads of its own.
class Globe
{
  public:
    struct Said
    {
        int level = -1;   ///< the finest that is drawn; -1: only the picture of the whole body
        int pictures = 0; ///< squares drawn
        int waiting = 0;  ///< squares that are still read
        int kept = 0;     ///< squares in the graphics memory
    };

    /// `arrived` is called in another thread when squares have been read.
    Globe(const Gl& functions, std::function<void()> arrived);
    ~Globe();
    Globe(const Globe&) = delete;
    Globe& operator=(const Globe&) = delete;

    /// Whether `folder` has squares. The same folder is read once.
    bool open(const QString& folder);
    /// The context was lost: nothing is in the graphics memory any more.
    void forget();
    /// Chooses what to draw and asks for what is missing; `complete`: waits until it is there.
    void look(const GlobeView& view, int whole, bool reduced, bool complete);
    /// Draws it with the program in use. `window` is its uniform for the part of a picture on a patch.
    void draw(GLint window, GLuint whole);
    Said said() const { return said_; }

  private:
    struct Patch
    {
        GLuint array = 0;
        GLuint points = 0;
        GLuint order = 0;
        GLsizei corners = 0;
        std::uint64_t used = 0;
    };
    struct Loaded
    {
        GLuint texture = 0;
        std::uint64_t used = 0;
    };
    struct Read
    {
        Tile tile;
        std::vector<QImage> pictures; ///< and its smaller copies; empty: it could not be read
    };

    void ask(const std::set<Tile>& wanted);
    void readAll(const TilePack& pack);
    void stop();
    bool take(bool all);
    void dropOld();
    const Patch& patch(const Tile& tile);

    const Gl& gl;
    std::function<void()> arrived_;
    QString folder_;
    std::shared_ptr<const TilePack> pack_;
    std::vector<GlobePiece> pieces_;
    std::map<Tile, Loaded> loaded_;
    std::map<Tile, Patch> patches_;
    std::set<Tile> broken_; ///< squares that cannot be read
    double radius_ = 0.0, flattening_ = 0.0;
    std::uint64_t frame_ = 0;
    Said said_;
    QMutex guard_; ///< of the four below, which the reading threads use as well
    std::deque<Tile> todo_;
    std::set<Tile> reading_;
    std::deque<Read> read_;
    int readers_ = 0;
    QThreadPool pool_;
};

} // namespace sms
