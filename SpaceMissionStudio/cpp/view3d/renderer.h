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
// Draws a Scene with OpenGL into a picture in memory. It keeps the shapes it was given, so that a lost context (a
// driver that starts again) costs a new upload and nothing else. One thread uses it.

#pragma once

#include "gl.h"
#include "globe.h"
#include "scene.h"

#include <QHash>

#include <functional>
#include <map>

namespace sms {

class Renderer
{
  public:
    /// `arrived` is called in another thread when more of the body's picture can be drawn.
    explicit Renderer(GlContext& context, std::function<void()> arrived = {});
    ~Renderer();
    Renderer(const Renderer&) = delete;
    Renderer& operator=(const Renderer&) = delete;

    /// The shapes' new numbers, whether or not the scene is drawn afterwards.
    void change(const std::vector<Change>& changes, const std::vector<int>& dropped);
    /// The picture, or a null one while the context is lost. `complete`: waits for all of the body's picture.
    QImage draw(const Scene& scene, bool complete);

    QString name() const { return context_.renderer; }
    bool software() const { return context_.software(); }
    /// What OpenGL or a shader said was wrong; empty: nothing.
    QString fault() const { return fault_; }
    QSize pictureSize(Picture picture) const;
    Globe::Said globe() const { return globe_.said(); }

  private:
    struct Shape
    {
        std::array<std::vector<float>, kParts> values;
        std::vector<std::uint32_t> triangles;
        std::array<GLuint, kParts> buffers{};
        std::array<std::size_t, kParts> room{};    ///< values the buffer can hold
        std::array<std::size_t, kParts> sent{};    ///< values up to here are in the buffer
        GLuint order = 0;
        GLuint array = 0;
        bool orderSent = false;
    };
    struct Program
    {
        GLuint id = 0;
        QHash<QByteArray, GLint> places;
    };
    struct Loaded
    {
        QString file;
        GLuint id = 0;
        QSize size;
    };

    bool start();
    void forget();
    void send(Shape& shape);
    void drawItem(const Item& item, const Scene& scene, const Turn& view, const Vec3& eye, bool complete);
    Program& program(Shade shade);
    GLint place(Program& of, const char* name);
    GLuint picture(Picture which, const QString& file);
    bool target(QSize size, int samples);

    GlContext& context_;
    const Gl& gl;
    bool started_ = false;
    std::map<int, Shape> shapes_;
    std::array<Program, kShades> programs_;
    std::array<Loaded, 3> pictures_;
    Globe globe_;
    GLuint none_ = 0; ///< a vertex array without points, for shapes made in the shader
    GLuint drawn_ = 0, drawnColour_ = 0, drawnDepth_ = 0;
    GLuint read_ = 0, readColour_ = 0;
    QSize size_;
    int samples_ = -1;
    QString fault_;
};

} // namespace sms
