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

#include "globe.h"

#include <QBuffer>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QImageReader>
#include <QtEndian>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <numbers>
#include <queue>
#include <utility>

namespace sms {

namespace {

constexpr double kPi = std::numbers::pi;
constexpr char kMagic[] = "SMSTILE1";
constexpr qint64 kHead = 16, kEntry = 24;       // [bytes] of a file and of each square in its list
constexpr std::uint32_t kMostInFile = 1U << 20; // squares; more is no file of ours
constexpr GLenum kAnisotropy = 0x84FE;          // GL_TEXTURE_MAX_ANISOTROPY, in every driver but not in OpenGL 3.3
constexpr int kSmooth = 8;                      // [-] samples of a square seen at a flat angle
constexpr double kSkirt = 2.0e-4;               // [-] of the radius: a rim downwards, so that no gap shows between patches
constexpr double kSendMs = 6.0;                 // [ms] of one picture for new squares
constexpr int kReadersAtOnce = 2;
constexpr std::size_t kTellAfter = 8;           // squares read before the view hears of them, while more are coming

// A square with its smaller copies takes 1.4 MB of graphics memory: at most 180 MB in all, 45 MB in reduced quality.
constexpr std::size_t kMost = 96, kMostReduced = 24;  // squares wanted for one picture
constexpr std::size_t kKeep = 128, kKeepReduced = 32; // squares kept, for the next picture
constexpr std::size_t kKeepPatches = 512;
constexpr double kCoarsest = 1.0, kCoarsestReduced = 2.0; // [-] pixels of the screen for one of a square

/// The point of the surface at the fractions `across` (from longitude -180 degrees) and `down` (from the north pole),
/// as a direction on a sphere: an ellipsoid is that sphere, flattened.
Vec3
onSphere(double across, double down)
{
    const double longitude = 2.0 * kPi * across - kPi, latitude = kPi / 2.0 - kPi * down;
    return {std::cos(latitude) * std::cos(longitude), std::cos(latitude) * std::sin(longitude), std::sin(latitude)};
}

Vec3
onBody(const Vec3& u, double radius, double flattening)
{
    return {radius * u.x, radius * u.y, radius * (1.0 - flattening) * u.z};
}

/// A ball around a square's ground.
struct Ball
{
    Vec3 middle;
    double size = 0.0;
};

template<typename Point>
Ball
around(const Tile& tile, Point point)
{
    const double wide = 1.0 / (2 << tile.level), high = 1.0 / (1 << tile.level);
    Ball ball{point(onSphere((tile.x + 0.5) * wide, (tile.y + 0.5) * high)), 0.0};
    for (const double i : {0.0, 0.5, 1.0}) {
        for (const double j : {0.0, 0.5, 1.0}) {
            const Vec3 at = point(onSphere((tile.x + i) * wide, (tile.y + j) * high));
            ball.size = std::max(ball.size, length(at - ball.middle));
        }
    }
    return ball;
}

/// `picture` and its copies of half the size each, down to one pixel, for ground that is far away or seen at a flat
/// angle. Light is averaged, not the numbers of sRGB. Made in the reading threads, so that the drawing one only copies.
std::vector<QImage>
withSmaller(QImage picture)
{
    static const std::array<float, 256> kLight = [] {
        std::array<float, 256> light{};
        for (std::size_t k = 0; k < light.size(); ++k) {
            const double v = static_cast<double>(k) / 255.0;
            light[k] = static_cast<float>(v <= 0.04045 ? v / 12.92 : std::pow((v + 0.055) / 1.055, 2.4));
        }
        return light;
    }();
    static const std::array<std::uint8_t, 4097> kNumber = [] {
        std::array<std::uint8_t, 4097> number{};
        for (std::size_t k = 0; k < number.size(); ++k) {
            const double v = static_cast<double>(k) / 4096.0;
            number[k] = static_cast<std::uint8_t>(
              std::lround(255.0 * (v <= 0.0031308 ? v * 12.92 : 1.055 * std::pow(v, 1.0 / 2.4) - 0.055)));
        }
        return number;
    }();
    std::vector<QImage> out{std::move(picture)};
    while (out.back().width() > 1 && out.back().height() > 1) {
        const QImage& from = out.back();
        QImage half(from.width() / 2, from.height() / 2, QImage::Format_RGB32);
        for (int y = 0; y < half.height(); ++y) {
            const auto* upper = reinterpret_cast<const QRgb*>(from.constScanLine(2 * y));
            const auto* lower = reinterpret_cast<const QRgb*>(from.constScanLine(2 * y + 1));
            auto* into = reinterpret_cast<QRgb*>(half.scanLine(y));
            for (int x = 0; x < half.width(); ++x) {
                const std::array<QRgb, 4> four{upper[2 * x], upper[2 * x + 1], lower[2 * x], lower[2 * x + 1]};
                const auto mean = [&](int shift) {
                    float sum = 0.0F;
                    for (const QRgb one : four) {
                        sum += kLight[(one >> shift) & 0xFFU];
                    }
                    return kNumber[static_cast<std::size_t>(sum * 1024.0F + 0.5F)];
                };
                into[x] = qRgb(mean(16), mean(8), mean(0));
            }
        }
        out.push_back(std::move(half));
    }
    return out;
}

/// Cells along a patch: no coarser than the sphere of the whole body (192 around), and finer close up.
int
cells(int level)
{
    return level <= 3 ? 24 : level == 4 ? 16 : 12;
}

} // namespace

// ------------------------------------------------------------------------------------------------ the files

std::shared_ptr<const TilePack>
TilePack::open(const QString& folder)
{
    const QDir dir(folder);
    auto pack = std::make_shared<TilePack>();
    for (const QString& name : dir.entryList({QStringLiteral("*.tiles")}, QDir::Files, QDir::Name)) {
        QFile file(dir.filePath(name));
        if (!file.open(QIODevice::ReadOnly)) {
            return nullptr;
        }
        const QByteArray head = file.read(kHead);
        if (head.size() != kHead || std::memcmp(head.constData(), kMagic, 8) != 0) {
            return nullptr;
        }
        const auto pixels = qFromLittleEndian<quint32>(head.constData() + 8);
        const auto count = qFromLittleEndian<quint32>(head.constData() + 12);
        if (count == 0 || count > kMostInFile || pixels == 0 || pixels > 4096 ||
            (pack->pixels_ != 0 && pixels != static_cast<quint32>(pack->pixels_))) {
            return nullptr;
        }
        pack->pixels_ = static_cast<int>(pixels);
        const QByteArray list = file.read(kEntry * count);
        if (list.size() != kEntry * count) {
            return nullptr;
        }
        const int number = static_cast<int>(pack->files_.size());
        pack->files_.push_back(file.fileName());
        for (quint32 k = 0; k < count; ++k) {
            const char* at = list.constData() + kEntry * k;
            std::array<quint32, 4> said{};
            for (std::size_t n = 0; n < said.size(); ++n) {
                said[n] = qFromLittleEndian<quint32>(at + 4 * n);
            }
            const Tile tile{static_cast<int>(said[0]), static_cast<int>(said[1]), static_cast<int>(said[2])};
            const Place place{number, said[3], qFromLittleEndian<quint64>(at + 16)};
            if (said[0] > 20 || said[1] >= (2U << said[0]) || said[2] >= (1U << said[0]) ||
                place.at + place.bytes > static_cast<std::uint64_t>(file.size())) {
                return nullptr;
            }
            pack->places_[tile] = place;
        }
    }
    return pack->places_.empty() ? nullptr : pack;
}

QImage
TilePack::load(const Tile& tile) const
{
    const auto found = places_.find(tile);
    if (found == places_.end()) {
        return {};
    }
    const Place& place = found->second;
    QFile file(files_[static_cast<std::size_t>(place.file)]);
    if (!file.open(QIODevice::ReadOnly) || !file.seek(static_cast<qint64>(place.at))) {
        return {};
    }
    QByteArray bytes = file.read(place.bytes);
    QBuffer buffer(&bytes);
    QImageReader reader(&buffer);
    const QImage picture = reader.read();
    if (picture.size() != QSize(pixels_, pixels_)) {
        if (!told_.exchange(true)) {
            qWarning("Could not read a square of %s: %s", qUtf8Printable(file.fileName()),
                     qUtf8Printable(reader.errorString()));
        }
        return {};
    }
    return picture.convertToFormat(QImage::Format_RGB32);
}

// ------------------------------------------------------------------------------------------------ what to draw

std::vector<GlobePiece>
piecesFor(const GlobeView& view, const TilePack& pack, int whole, double coarsest, std::size_t most)
{
    struct Node
    {
        GlobePiece piece;
        double pixels = 0.0; ///< of the screen, for one of the picture
        bool operator<(const Node& o) const { return pixels < o.pixels; }
    };
    const double polar = 1.0 - view.flattening;
    const Vec3 eye{view.eye.x / view.radius, view.eye.y / view.radius, view.eye.z / (view.radius * polar)};
    const double height = std::max(length(view.eye) - view.radius, 1.0e-6);
    const auto seen = [&](const Tile& tile, double& away) {
        // On the sphere that the ellipsoid is when stretched, a point u is before the horizon where u . eye > 1.
        const Ball round = around(tile, [](const Vec3& u) { return u; });
        if (length(eye) > 1.0 && dot(round.middle, eye) + round.size * length(eye) < 1.0) {
            return false;
        }
        const Ball ball = around(tile, [&](const Vec3& u) { return onBody(u, view.radius, view.flattening); });
        const Vec3 at = view.toCamera * (ball.middle - view.eye);
        const auto outside = [&](double side, double lens) {
            return view.level > 0.0 ? (std::abs(side) - ball.size) * lens > view.level
                                    : std::abs(side) * lens > -at.z + ball.size * std::sqrt(1.0 + lens * lens);
        };
        away = view.level > 0.0 ? view.level : std::max(length(at) - ball.size, height);
        return !outside(at.x, view.lensAcross) && !outside(at.y, view.lensUp);
    };
    const auto pixels = [&](int level, double away) {
        const double ground = kPi * view.radius / (static_cast<double>(1 << level) * pack.pixels());
        return ground * view.high * view.lensUp / (2.0 * away);
    };

    std::priority_queue<Node> next;
    std::vector<GlobePiece> pieces;
    const auto add = [&](const GlobePiece& piece) {
        double away = 0.0;
        if (seen(piece.patch, away)) {
            next.push({piece, pixels(piece.picture.level < 0 ? whole : piece.picture.level, away)});
        }
    };
    const int first = pack.coarsest();
    for (int y = 0; y < 1 << first; ++y) {
        for (int x = 0; x < 2 << first; ++x) {
            add({{first, x, y}});
        }
    }
    std::size_t used = 0;
    while (!next.empty()) {
        const Node node = next.top();
        next.pop();
        GlobePiece piece = node.piece;
        const Tile& patch = piece.patch;
        if (node.pixels <= coarsest) {
            pieces.push_back(piece);
        } else if (piece.picture != patch) { // its own square, where there is one
            if (used < most && pack.has(patch)) {
                ++used;
                piece.picture = patch;
                add(piece);
            } else {
                pieces.push_back(piece);
            }
        } else {
            std::array<Tile, 4> parts;
            bool finer = false;
            for (int k = 0; k < 4; ++k) {
                parts[static_cast<std::size_t>(k)] = {patch.level + 1, 2 * patch.x + k % 2, 2 * patch.y + k / 2};
                finer = finer || pack.has(parts[static_cast<std::size_t>(k)]);
            }
            if (!finer || used >= most) {
                pieces.push_back(piece);
                continue;
            }
            for (const Tile& part : parts) {
                add({part, piece.picture});
            }
        }
    }
    return pieces;
}

// ------------------------------------------------------------------------------------------------ drawing it

Globe::Globe(const Gl& functions, std::function<void()> arrived) : gl(functions), arrived_(std::move(arrived))
{
    pool_.setMaxThreadCount(kReadersAtOnce);
}

Globe::~Globe()
{
    stop();
}

bool
Globe::open(const QString& folder)
{
    if (folder != folder_) {
        stop();
        folder_ = folder;
        pack_ = folder.isEmpty() ? nullptr : TilePack::open(folder);
        for (auto& [tile, loaded] : loaded_) {
            gl.glDeleteTextures(1, &loaded.texture);
        }
        loaded_.clear();
        broken_.clear();
        said_ = {};
    }
    return pack_ != nullptr;
}

void
Globe::forget()
{
    loaded_.clear();
    patches_.clear();
}

/// The squares to read next, coarse ones first. What waited from an earlier picture and is not among them is left out.
void
Globe::ask(const std::set<Tile>& wanted)
{
    const QMutexLocker lock(&guard_);
    todo_.clear();
    for (const Tile& tile : wanted) {
        const bool here = std::any_of(read_.begin(), read_.end(), [&](const Read& read) { return read.tile == tile; });
        if (!here && !loaded_.contains(tile) && !broken_.contains(tile) && !reading_.contains(tile)) {
            todo_.push_back(tile);
        }
    }
    for (; readers_ < kReadersAtOnce && readers_ < std::ssize(todo_); ++readers_) {
        pool_.start([this, pack = pack_] { readAll(*pack); });
    }
}

/// A reading thread: until nothing is left to read.
void
Globe::readAll(const TilePack& pack)
{
    QMutexLocker lock(&guard_);
    while (!todo_.empty()) {
        const Tile tile = todo_.front();
        todo_.pop_front();
        reading_.insert(tile);
        lock.unlock();
        QImage picture = pack.load(tile);
        std::vector<QImage> pictures = picture.isNull() ? std::vector<QImage>{} : withSmaller(std::move(picture));
        lock.relock();
        reading_.erase(tile);
        read_.push_back({tile, std::move(pictures)});
        if (arrived_ && (read_.size() % kTellAfter == 0 || (todo_.empty() && reading_.empty()))) {
            arrived_();
        }
    }
    --readers_;
}

/// Nothing is read any more, and what has been read is forgotten.
void
Globe::stop()
{
    {
        const QMutexLocker lock(&guard_);
        todo_.clear();
    }
    pool_.waitForDone();
    read_.clear();
}

/// Brings squares that have been read to the graphics memory: all, or what fits into one picture's time. True: some
/// are left for the next picture.
bool
Globe::take(bool all)
{
    QElapsedTimer clock;
    clock.start();
    while (all || clock.nsecsElapsed() < static_cast<qint64>(kSendMs * 1.0e6)) {
        Read next;
        {
            const QMutexLocker lock(&guard_);
            if (read_.empty()) {
                return false;
            }
            next = std::move(read_.front());
            read_.pop_front();
        }
        if (next.pictures.empty()) {
            broken_.insert(next.tile);
            continue;
        }
        Loaded& loaded = loaded_[next.tile];
        loaded.used = frame_;
        gl.glGenTextures(1, &loaded.texture);
        gl.glBindTexture(GL_TEXTURE_2D, loaded.texture);
        GLint level = 0;
        for (const QImage& picture : next.pictures) {
            gl.glTexImage2D(GL_TEXTURE_2D, level++, GL_SRGB8, picture.width(), picture.height(), 0, GL_BGRA,
                            GL_UNSIGNED_INT_8_8_8_8_REV, picture.constBits());
        }
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        gl.glTexParameteri(GL_TEXTURE_2D, kAnisotropy, kSmooth);
        gl.glGetError(); // a driver without it goes on without it
    }
    const QMutexLocker lock(&guard_);
    return !read_.empty();
}

void
Globe::look(const GlobeView& view, int whole, bool reduced, bool complete)
{
    if (view.radius != radius_ || view.flattening != flattening_) {
        for (auto& [tile, patch] : patches_) {
            gl.glDeleteBuffers(1, &patch.points);
            gl.glDeleteBuffers(1, &patch.order);
            gl.glDeleteVertexArrays(1, &patch.array);
        }
        patches_.clear();
        radius_ = view.radius;
        flattening_ = view.flattening;
    }
    ++frame_;
    pieces_ = piecesFor(view, *pack_, whole, reduced ? kCoarsestReduced : kCoarsest, reduced ? kMostReduced : kMost);
    std::set<Tile> wanted;
    for (const GlobePiece& piece : pieces_) {
        for (Tile tile = piece.picture; tile.level >= pack_->coarsest(); tile = {tile.level - 1, tile.x / 2, tile.y / 2}) {
            wanted.insert(tile); // and the coarser ones: they are shown first, and again when the camera goes back
        }
    }
    ask(wanted);
    if (complete) {
        pool_.waitForDone();
    }
    const bool left = take(complete);
    for (const Tile& tile : wanted) {
        const auto found = loaded_.find(tile);
        if (found != loaded_.end()) {
            found->second.used = frame_;
        }
    }
    // Until its own square is there, a piece shows the next coarser one.
    said_ = {};
    std::set<Tile> shown;
    for (GlobePiece& piece : pieces_) {
        Tile& picture = piece.picture;
        while (picture.level >= pack_->coarsest() && !loaded_.contains(picture)) {
            picture = {picture.level - 1, picture.x / 2, picture.y / 2};
        }
        if (picture.level < pack_->coarsest()) {
            picture.level = -1;
        } else {
            shown.insert(picture);
            said_.level = std::max(said_.level, picture.level);
        }
    }
    said_.pictures = static_cast<int>(shown.size());
    {
        const QMutexLocker lock(&guard_);
        said_.waiting = static_cast<int>(todo_.size() + reading_.size() + read_.size());
    }
    const std::size_t keep = reduced ? kKeepReduced : kKeep;
    while (loaded_.size() > keep) {
        const auto oldest = std::min_element(loaded_.begin(), loaded_.end(),
                                             [](const auto& a, const auto& b) { return a.second.used < b.second.used; });
        if (oldest->second.used == frame_) {
            break;
        }
        gl.glDeleteTextures(1, &oldest->second.texture);
        loaded_.erase(oldest);
    }
    said_.kept = static_cast<int>(loaded_.size());
    if (left && arrived_) {
        arrived_();
    }
}

/// The ground of a square: points in two parts as every shape has them (scene.h), and a rim that goes down.
const Globe::Patch&
Globe::patch(const Tile& tile)
{
    Patch& made = patches_[tile];
    made.used = frame_;
    if (made.array != 0) {
        return made;
    }
    const int n = cells(tile.level), row = n + 3;
    std::vector<float> values;
    values.reserve(static_cast<std::size_t>(row * row) * 11);
    const auto push = [&](const Vec3& v) {
        values.insert(values.end(), {static_cast<float>(v.x), static_cast<float>(v.y), static_cast<float>(v.z)});
    };
    for (int i = -1; i <= n + 1; ++i) {
        for (int j = -1; j <= n + 1; ++j) {
            const double down = std::clamp(i, 0, n) / static_cast<double>(n);
            const double across = std::clamp(j, 0, n) / static_cast<double>(n);
            const bool rim = i < 0 || j < 0 || i > n || j > n;
            const Vec3 u = onSphere((tile.x + across) / (2 << tile.level), (tile.y + down) / (1 << tile.level));
            const Vec3 at = onBody(u, radius_, flattening_) * (rim ? 1.0 - kSkirt * (6.0 / tile.level) : 1.0);
            const Vec3 coarse{static_cast<float>(at.x), static_cast<float>(at.y), static_cast<float>(at.z)};
            push(coarse);
            push(at - coarse);
            push(unit({u.x, u.y, u.z / (1.0 - flattening_)}));
            values.insert(values.end(), {static_cast<float>(across), static_cast<float>(down)});
        }
    }
    std::vector<std::uint32_t> order;
    for (int i = 0; i < row - 1; ++i) {
        for (int j = 0; j < row - 1; ++j) {
            const auto a = static_cast<std::uint32_t>(i * row + j), c = a + static_cast<std::uint32_t>(row);
            order.insert(order.end(), {a, c, c + 1, a, c + 1, a + 1});
        }
    }
    made.corners = static_cast<GLsizei>(order.size());
    gl.glGenVertexArrays(1, &made.array);
    gl.glBindVertexArray(made.array);
    gl.glGenBuffers(1, &made.points);
    gl.glBindBuffer(GL_ARRAY_BUFFER, made.points);
    gl.glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(values.size() * sizeof(float)), values.data(), GL_STATIC_DRAW);
    std::uintptr_t from = 0;
    for (const auto& [part, size] : {std::pair{0U, 3}, {1U, 3}, {2U, 3}, {4U, 2}}) { // as Part counts them
        gl.glEnableVertexAttribArray(part);
        gl.glVertexAttribPointer(part, size, GL_FLOAT, GL_FALSE, 11 * sizeof(float), reinterpret_cast<const void*>(from));
        from += static_cast<std::uintptr_t>(size) * sizeof(float);
    }
    gl.glGenBuffers(1, &made.order);
    gl.glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, made.order);
    gl.glBufferData(GL_ELEMENT_ARRAY_BUFFER, static_cast<GLsizeiptr>(order.size() * sizeof(std::uint32_t)), order.data(),
                    GL_STATIC_DRAW);
    return made;
}

void
Globe::draw(GLint window, GLuint whole)
{
    for (const GlobePiece& piece : pieces_) {
        const Tile& at = piece.patch;
        const Tile& of = piece.picture;
        const Patch& ground = patch(at);
        if (of.level < 0) { // the whole picture has its south at the bottom, a square its north
            const double wide = 1.0 / (2 << at.level), high = 1.0 / (1 << at.level);
            gl.glUniform4f(window, static_cast<float>(at.x * wide), static_cast<float>(1.0 - at.y * high),
                           static_cast<float>(wide), static_cast<float>(-high));
            gl.glBindTexture(GL_TEXTURE_2D, whole);
        } else {
            const int finer = at.level - of.level;
            const double part = 1.0 / (1 << finer);
            gl.glUniform4f(window, static_cast<float>((at.x - (of.x << finer)) * part),
                           static_cast<float>((at.y - (of.y << finer)) * part), static_cast<float>(part),
                           static_cast<float>(part));
            gl.glBindTexture(GL_TEXTURE_2D, loaded_.at(of).texture);
        }
        gl.glBindVertexArray(ground.array);
        gl.glDrawElements(GL_TRIANGLES, ground.corners, GL_UNSIGNED_INT, nullptr);
    }
    if (patches_.size() > kKeepPatches) {
        dropOld();
    }
}

void
Globe::dropOld()
{
    for (auto it = patches_.begin(); it != patches_.end();) {
        if (it->second.used == frame_) {
            ++it;
            continue;
        }
        gl.glDeleteBuffers(1, &it->second.points);
        gl.glDeleteBuffers(1, &it->second.order);
        gl.glDeleteVertexArrays(1, &it->second.array);
        it = patches_.erase(it);
    }
}

} // namespace sms
