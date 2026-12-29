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

#include "renderer.h"

#include <numbers>
#include <span>

namespace sms {

namespace {

// Distances from a millimetre to the planets fit one depth buffer when it holds the logarithm of the distance.
constexpr double kNearest = 1.0e-6;   // [km] nothing closer to the camera is drawn
constexpr double kDepthFine = 1000.0; // [1/km] depths are told apart in proportion from 1 m on
constexpr int kSmoothTexture = 4;     // [-] samples of a texture seen at a flat angle
constexpr GLenum kAnisotropy = 0x84FE; // GL_TEXTURE_MAX_ANISOTROPY, in every driver but not in OpenGL 3.3

constexpr const char* kPoints = R"(#version 330 core
layout(location = 0) in vec3 position;
layout(location = 1) in vec3 remainder;
layout(location = 2) in vec3 normal;
layout(location = 3) in vec3 ownColour;
layout(location = 4) in vec2 texturePlace;
layout(location = 5) in float along;
uniform mat3 turn;        // the item's own axes, scaled, to the camera's
uniform mat3 normalTurn;
uniform vec3 eye;         // the camera in the item's own coordinates, in two parts as the points are
uniform vec3 eyeRemainder;
uniform vec2 lens;
uniform vec2 disc;        // half the size of a glow, in parts of the picture
uniform vec4 window;      // the part of the picture that is on this shape: where it begins, and its size
uniform float dotPx;
uniform float nearest;
uniform float level;      // the distance everything is drawn at with parallel rays; 0: the farther, the smaller
uniform vec2 pixels;
out vec3 toSurface;
out vec3 surfaceNormal;
out vec3 pointColour;
out vec2 at;
out vec2 plane;
out float way;
out float away;
void main() {
  vec3 p = turn * ((position - eye) + (remainder - eyeRemainder));
  toSurface = p;
  surfaceNormal = normalTurn * normal;
  pointColour = ownColour;
  at = window.xy + window.zw * texturePlace;
  plane = position.xy;
  way = along;
  away = -p.z;
#ifdef STROKE
  vec3 q = turn * ((normal - eye) - eyeRemainder);  // the other end of this piece
  if (level == 0.0 && away < nearest && -q.z > nearest) {  // the end behind the camera is cut off
    p = mix(p, q, (nearest - away) / (-q.z - away));
    away = nearest;
  }
  vec2 here = vec2(p.x, -p.y) * lens / (level > 0.0 ? level : max(away, nearest)) * pixels;
  vec2 there = vec2(q.x, -q.y) * lens / (level > 0.0 ? level : max(-q.z, nearest)) * pixels;
  vec2 ahead = there - here;
  ahead = length(ahead) > 1e-6 ? normalize(ahead) : vec2(1.0, 0.0);
#endif
  float w = level > 0.0 ? level : away;
  gl_Position = vec4(p.x * lens.x, -p.y * lens.y, level > 0.0 ? 0.0 : away - 2.0 * nearest, w);
#ifdef STROKE
  vec2 aside = vec2(-ahead.y, ahead.x) * texturePlace.x;
  if (dotPx > 1.5) aside -= 0.5 * ahead;  // the pieces of a wide line meet without a gap
  gl_Position.xy += 2.0 * dotPx * aside / pixels * w;
#endif
  gl_PointSize = dotPx;
#ifdef GLOW
  plane = vec2(gl_VertexID % 2, gl_VertexID / 2) * 2.0 - 1.0;
  gl_Position.xy += plane * disc * away;
#endif
#ifdef SKY
  gl_Position.z = 0.0;
#endif
}
)";

// A piece of a line as two triangles of a width on the screen. Its ends come from kPoints under the names of kAsEnds.
constexpr const char* kWide = R"(#version 330 core
layout(lines) in;
layout(triangle_strip, max_vertices = 4) out;
in vec3 endToSurface[];
in vec3 endColour[];
in float endWay[];
uniform vec2 lens;
uniform float dotPx;
uniform float nearest;
uniform float level;
uniform vec2 pixels;
out vec3 toSurface;
out vec3 surfaceNormal;
out vec3 pointColour;
out vec2 at;
out vec2 plane;
out float way;
out float away;
vec2 onScreen(vec3 p) { return vec2(p.x, -p.y) * lens * pixels / (level > 0.0 ? level : -p.z); }
void corners(vec3 p, float along, vec3 tint, vec2 aside) {
  for (int side = -1; side <= 1; side += 2) {
    toSurface = p;
    surfaceNormal = vec3(0.0);
    pointColour = tint;
    at = plane = vec2(0.0);
    way = along;
    away = -p.z;
    float w = level > 0.0 ? level : away;
    gl_Position = vec4(p.x * lens.x, -p.y * lens.y, level > 0.0 ? 0.0 : away - 2.0 * nearest, w);
    gl_Position.xy += float(side) * aside / pixels * w;
    EmitVertex();
  }
}
void main() {
  vec3 a = endToSurface[0], b = endToSurface[1];
  float wayA = endWay[0], wayB = endWay[1];
  if (level == 0.0) {  // what is behind the camera is cut off
    if (max(-a.z, -b.z) <= nearest) return;
    float cut = clamp((nearest + a.z) / (a.z - b.z), 0.0, 1.0);
    if (-a.z < nearest) {
      a = vec3(mix(a.xy, b.xy, cut), -nearest);
      wayA = mix(wayA, wayB, cut);
    } else if (-b.z < nearest) {
      b = vec3(mix(a.xy, b.xy, cut), -nearest);
      wayB = mix(wayA, wayB, cut);
    }
  }
  vec2 ahead = onScreen(b) - onScreen(a);
  if (length(ahead) < 1e-6) return;
  vec2 aside = normalize(vec2(-ahead.y, ahead.x)) * dotPx;
  corners(a, wayA, endColour[0], aside);
  corners(b, wayB, endColour[1], aside);
  EndPrimitive();
}
)";
constexpr const char* kAsEnds = "#define toSurface endToSurface\n#define pointColour endColour\n#define way endWay\n"
                                "#define surfaceNormal endNormal\n#define at endAt\n#define plane endPlane\n"
                                "#define away endAway\n";

constexpr const char* kColours = R"(#version 330 core
in vec3 toSurface;
in vec3 surfaceNormal;
in vec3 pointColour;
in vec2 at;
in vec2 plane;
in float way;
in float away;
uniform vec4 colour;
uniform bool ownColours;
uniform bool textured;
uniform sampler2D picture;
uniform vec3 light;       // to the Sun, in the camera's axes
uniform vec2 dash;
uniform vec2 depth;       // the scale and the end of the logarithm
uniform vec2 reach;       // with parallel rays: the end of all distances and the distance of the target; else 0
uniform vec3 lighting;
uniform float sunlight;   // the part of the Sun's light that a spacecraft gets
uniform int mark;         // the number of a Dot
uniform float before;     // the part of its distance that a wide line is drawn nearer
out vec4 result;
const float kPi = 3.14159265358979;
const float kSun = 2.6;
const float kElsewhere = 0.1;
vec3 seen(vec3 c) {       // linear light to sRGB
  c = clamp(c, 0.0, 1.0);
  return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}
void main() {
  if (dash.y > 0.0 && mod(way, dash.x + dash.y) > dash.x) discard;
  vec4 c = colour;
  if (ownColours) c.rgb = pointColour;
  if (textured) c.rgb *= texture(picture, at).rgb;
#ifdef LIT
  vec3 n = normalize(surfaceNormal);
  vec3 v = -normalize(toSurface);
  if (dot(n, v) < 0.0) n = -n;  // the back of a thin part is lit as its front
  float facing = max(dot(n, light), 0.0);
#ifdef SHINY
  const float metal = 0.15, rough = 0.36;  // the square of a roughness of 0.6
  vec3 h = normalize(light + v);
  float nv = max(dot(n, v), 1e-4), nh = max(dot(n, h), 0.0), vh = max(dot(v, h), 0.0);
  float r2 = rough * rough;
  float spread = r2 / (kPi * pow(nh * nh * (r2 - 1.0) + 1.0, 2.0));
  float shadow = 0.5 / max(facing * sqrt(r2 + (1.0 - r2) * nv * nv) + nv * sqrt(r2 + (1.0 - r2) * facing * facing),
                           1e-6);
  vec3 mirror = mix(vec3(0.04), c.rgb, metal);
  mirror += (1.0 - mirror) * pow(1.0 - vh, 5.0);
  c.rgb = (c.rgb * (1.0 - metal) / kPi + mirror * spread * shadow) * facing * kSun * sunlight
          + c.rgb * (1.0 - metal) / kPi * kElsewhere;
#else
  c.rgb *= (facing * kSun + kElsewhere) / kPi;
#endif
#endif
#ifdef FACET
  vec3 n = normalize(cross(dFdx(toSurface), dFdy(toSurface)));
  if (dot(n, toSurface) > 0.0) n = -n;
  float shine = pow(max(dot(n, normalize(light + vec3(0.0, 0.0, 1.0))), 0.0), 30.0);
  c.rgb = seen(c.rgb) * min(lighting.x + lighting.y * max(dot(n, light), 0.0), 1.0) + lighting.z * shine;
  result = vec4(clamp(c.rgb, 0.0, 1.0), c.a);
#endif
#ifdef RIM
  float r = length(plane);
  float glow = r < 1.0 ? smoothstep(0.97, 1.0, r) : 1.0 - smoothstep(1.0, 1.06, r);
  float lit = clamp(dot(vec3(plane / max(r, 1e-6), 0.0), light) * 0.8 + 0.45, 0.0, 1.0);
  c.a = glow * glow * lit * 0.85;
#endif
#ifdef GLOW
  float r = length(plane);
  c.a = r < 0.12 ? 1.0 : r < 0.3 ? mix(1.0, 0.35, (r - 0.12) / 0.18) : mix(0.35, 0.0, clamp((r - 0.3) / 0.7, 0.0, 1.0));
#endif
#ifdef DOTS
  vec2 corner = abs(gl_PointCoord * 2.0 - 1.0);
  float off = mark == 1 ? corner.x + corner.y : length(corner);
  if (mark == 2) off = max(off, 1.6 - off);  // a hole in the middle
  if (mark == 3) off = max(max(corner.x, corner.y), min(corner.x, corner.y) + 0.65);
  c.a *= 1.0 - smoothstep(0.8, 1.0, off);
#endif
#ifdef RIM
  result = vec4(c.rgb * c.a, c.a);  // fades out towards both edges of the ring
#elif !defined(FACET)
  result = vec4(seen(c.rgb), c.a);
#endif
#ifndef SKY
  float from = away;
#ifdef STROKE
  from -= 0.003 * (reach.x > 0.0 ? reach.y : away);  // before the surface it is on
#endif
#ifdef WIDE
  from -= before * (reach.x > 0.0 ? reach.y : away);
#endif
#ifdef DOTS
  from -= 0.006 * (reach.x > 0.0 ? reach.y : away);  // and a marker before the line it is on
#endif
  gl_FragDepth = reach.x > 0.0 ? from / reach.x : log2(1.0 + depth.x * from) * depth.y;
#endif
}
)";

const char*
settings(Shade shade)
{
    switch (shade) {
        case Shade::Matt: return "#define LIT\n";
        case Shade::Shiny: return "#define LIT\n#define SHINY\n";
        case Shade::Sky: return "#define SKY\n";
        case Shade::Rim: return "#define RIM\n";
        case Shade::Glow: return "#define GLOW\n";
        case Shade::Dots: return "#define DOTS\n";
        case Shade::Facet: return "#define FACET\n";
        case Shade::Stroke: return "#define STROKE\n";
        case Shade::Wide: return "#define WIDE\n";
        case Shade::Plain: break;
    }
    return "";
}

std::array<float, 9>
columns(const Turn& turn, double scale)
{
    std::array<float, 9> out{};
    for (std::size_t r = 0; r < 3; ++r) {
        for (std::size_t c = 0; c < 3; ++c) {
            out[3 * c + r] = static_cast<float>(turn.m[3 * r + c] * scale);
        }
    }
    return out;
}

} // namespace

std::array<float, 4>
linear(const QColor& colour, double opacity)
{
    const auto light = [](double v) {
        return static_cast<float>(v <= 0.04045 ? v / 12.92 : std::pow((v + 0.055) / 1.055, 2.4));
    };
    return {light(colour.redF()), light(colour.greenF()), light(colour.blueF()), static_cast<float>(opacity)};
}

void
Strokes::line(const Vec3& from, const Vec3& to, double way, const std::array<float, 4>& tint)
{
    const auto add = [](std::vector<float>& into, const Vec3& v) {
        into.insert(into.end(), {static_cast<float>(v.x), static_cast<float>(v.y), static_cast<float>(v.z)});
    };
    const auto first = static_cast<std::uint32_t>(position.size() / 3);
    for (const int end : {0, 1}) {
        for (const float side : {-0.5F, 0.5F}) {
            add(position, end == 0 ? from : to);
            add(normal, end == 0 ? to : from);
            colour.insert(colour.end(), tint.begin(), tint.begin() + 3);
            texture.insert(texture.end(), {end == 0 ? side : -side, 0.0F});
            along.push_back(static_cast<float>(way + (end == 0 ? 0.0 : length(to - from))));
        }
    }
    for (const std::uint32_t corner : {0U, 1U, 2U, 2U, 1U, 3U}) {
        triangles.push_back(first + corner);
    }
}

Renderer::Renderer(GlContext& context, std::function<void()> arrived)
  : context_(context), gl(context.gl), globe_(context.gl, std::move(arrived))
{
}

Renderer::~Renderer()
{
    context_.release(); // what OpenGL holds goes with the context
}

void
Renderer::change(const std::vector<Change>& changes, const std::vector<int>& dropped)
{
    for (const Change& next : changes) {
        Shape& shape = shapes_[next.shape];
        if (!next.triangles.empty()) {
            shape.triangles = next.triangles;
            shape.orderSent = false;
        }
        if (next.values.empty()) {
            continue;
        }
        const auto part = static_cast<std::size_t>(next.part);
        std::vector<float>& kept = shape.values[part];
        if (kept.size() < next.first + next.values.size()) {
            kept.resize(next.first + next.values.size());
        }
        std::copy(next.values.begin(), next.values.end(), kept.begin() + static_cast<std::ptrdiff_t>(next.first));
        shape.sent[part] = std::min(shape.sent[part], next.first);
    }
    // Shape numbers are not used again, so what is dropped goes last.
    for (const int gone : dropped) {
        const auto found = shapes_.find(gone);
        if (found == shapes_.end()) {
            continue;
        }
        if (started_ && context_.take()) {
            gl.glDeleteBuffers(kParts, found->second.buffers.data());
            gl.glDeleteBuffers(1, &found->second.order);
            gl.glDeleteVertexArrays(1, &found->second.array);
        }
        shapes_.erase(found);
    }
}

QSize
Renderer::pictureSize(Picture picture) const
{
    return pictures_[static_cast<std::size_t>(picture)].size;
}

/// Nothing of the old context is there any more; the shapes' numbers are.
void
Renderer::forget()
{
    for (auto& [number, shape] : shapes_) {
        shape.buffers = {};
        shape.room = {};
        shape.sent = {};
        shape.order = shape.array = 0;
        shape.orderSent = false;
    }
    programs_ = {};
    pictures_ = {};
    globe_.forget();
    none_ = drawn_ = drawnColour_ = drawnDepth_ = read_ = readColour_ = 0;
    size_ = {};
    samples_ = -1;
}

bool
Renderer::start()
{
    if (!context_.take()) {
        started_ = false;
        return false;
    }
    if (!started_) {
        forget();
        gl.glGenVertexArrays(1, &none_);
        gl.glEnable(GL_PROGRAM_POINT_SIZE);
        gl.glPixelStorei(GL_PACK_ALIGNMENT, 4);
        gl.glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
        started_ = true;
    }
    return true;
}

Renderer::Program&
Renderer::program(Shade shade)
{
    Program& made = programs_[static_cast<std::size_t>(shade)];
    if (made.id != 0) {
        return made;
    }
    made.id = gl.glCreateProgram();
    const bool wide = shade == Shade::Wide;
    for (const auto& [kind, source] :
         {std::pair{GL_VERTEX_SHADER, kPoints}, {GL_GEOMETRY_SHADER, kWide}, {GL_FRAGMENT_SHADER, kColours}}) {
        if (kind == GL_GEOMETRY_SHADER && !wide) {
            continue;
        }
        QByteArray text(source);
        if (wide && kind == GL_VERTEX_SHADER) {
            text.insert(text.indexOf('\n') + 1, kAsEnds);
        }
        text.insert(text.indexOf('\n') + 1, settings(shade)); // after the version
        const GLuint part = gl.glCreateShader(static_cast<GLenum>(kind));
        const char* line = text.constData();
        gl.glShaderSource(part, 1, &line, nullptr);
        gl.glCompileShader(part);
        GLint good = 0;
        gl.glGetShaderiv(part, GL_COMPILE_STATUS, &good);
        if (good == 0) {
            std::array<char, 2000> said{};
            gl.glGetShaderInfoLog(part, said.size(), nullptr, said.data());
            fault_ = QString::fromUtf8(said.data());
        }
        gl.glAttachShader(made.id, part);
        gl.glDeleteShader(part); // when the program goes
    }
    gl.glLinkProgram(made.id);
    GLint good = 0;
    gl.glGetProgramiv(made.id, GL_LINK_STATUS, &good);
    if (good == 0 && fault_.isEmpty()) {
        std::array<char, 2000> said{};
        gl.glGetProgramInfoLog(made.id, said.size(), nullptr, said.data());
        fault_ = QString::fromUtf8(said.data());
    }
    return made;
}

GLint
Renderer::place(Program& of, const char* name)
{
    const auto found = of.places.constFind(name);
    if (found != of.places.constEnd()) {
        return *found;
    }
    return *of.places.insert(name, gl.glGetUniformLocation(of.id, name));
}

GLuint
Renderer::picture(Picture which, const QString& file)
{
    Loaded& loaded = pictures_[static_cast<std::size_t>(which)];
    if (loaded.file == file) {
        return loaded.id;
    }
    const QImage image = QImage(file).convertToFormat(QImage::Format_RGB32).flipped(Qt::Vertical);
    if (loaded.id != 0) {
        gl.glDeleteTextures(1, &loaded.id);
    }
    loaded = {file, 0, image.size()};
    if (image.isNull()) {
        return 0;
    }
    gl.glGenTextures(1, &loaded.id);
    gl.glBindTexture(GL_TEXTURE_2D, loaded.id);
    gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_SRGB8, image.width(), image.height(), 0, GL_BGRA, GL_UNSIGNED_INT_8_8_8_8_REV,
                    image.constBits());
    gl.glGenerateMipmap(GL_TEXTURE_2D);
    gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
    gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    gl.glTexParameteri(GL_TEXTURE_2D, kAnisotropy, kSmoothTexture);
    gl.glGetError(); // a driver without it goes on without it
    return loaded.id;
}

/// The surfaces the scene is drawn on: one with `samples` a pixel, and one of a plain picture to read it from.
bool
Renderer::target(QSize size, int samples)
{
    if (size == size_ && samples == samples_) {
        return true;
    }
    for (const GLuint old : {drawn_, read_}) {
        gl.glDeleteFramebuffers(1, &old);
    }
    for (const GLuint old : {drawnColour_, drawnDepth_, readColour_}) {
        gl.glDeleteRenderbuffers(1, &old);
    }
    const auto buffer = [&](GLuint& made, GLenum format, int smooth) {
        gl.glGenRenderbuffers(1, &made);
        gl.glBindRenderbuffer(GL_RENDERBUFFER, made);
        gl.glRenderbufferStorageMultisample(GL_RENDERBUFFER, smooth, format, size.width(), size.height());
    };
    buffer(drawnColour_, GL_RGBA8, samples);
    buffer(drawnDepth_, GL_DEPTH24_STENCIL8, samples);
    buffer(readColour_, GL_RGBA8, 0);
    gl.glGenFramebuffers(1, &read_);
    gl.glBindFramebuffer(GL_FRAMEBUFFER, read_);
    gl.glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER, readColour_);
    gl.glGenFramebuffers(1, &drawn_);
    gl.glBindFramebuffer(GL_FRAMEBUFFER, drawn_);
    gl.glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_RENDERBUFFER, drawnColour_);
    gl.glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_STENCIL_ATTACHMENT, GL_RENDERBUFFER, drawnDepth_);
    size_ = size;
    samples_ = samples;
    return gl.glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE;
}

/// Brings the shape's new numbers to the graphics card. A buffer that grows gets twice the room it needs, so that a
/// live run's path is not sent again with every new point.
void
Renderer::send(Shape& shape)
{
    if (shape.array == 0) {
        gl.glGenVertexArrays(1, &shape.array);
    }
    gl.glBindVertexArray(shape.array);
    for (std::size_t part = 0; part < kParts; ++part) {
        const std::vector<float>& values = shape.values[part];
        if (values.empty() || shape.sent[part] == values.size()) {
            continue;
        }
        const auto bytes = [](std::size_t count) { return static_cast<GLsizeiptr>(count * sizeof(float)); };
        if (shape.buffers[part] == 0) {
            gl.glGenBuffers(1, &shape.buffers[part]);
        }
        gl.glBindBuffer(GL_ARRAY_BUFFER, shape.buffers[part]);
        if (shape.room[part] < values.size()) {
            const bool grows = shape.room[part] > 0;
            shape.room[part] = values.size() * (grows ? 2 : 1);
            shape.sent[part] = 0;
            gl.glBufferData(GL_ARRAY_BUFFER, bytes(shape.room[part]), nullptr, GL_DYNAMIC_DRAW);
            gl.glEnableVertexAttribArray(static_cast<GLuint>(part));
            gl.glVertexAttribPointer(static_cast<GLuint>(part), kPartSize[part], GL_FLOAT, GL_FALSE, 0, nullptr);
        }
        const std::size_t from = shape.sent[part];
        gl.glBufferSubData(GL_ARRAY_BUFFER, bytes(from), bytes(values.size() - from), values.data() + from);
        shape.sent[part] = values.size();
    }
    if (!shape.triangles.empty() && !shape.orderSent) {
        if (shape.order == 0) {
            gl.glGenBuffers(1, &shape.order);
        }
        gl.glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, shape.order);
        gl.glBufferData(GL_ELEMENT_ARRAY_BUFFER,
                        static_cast<GLsizeiptr>(shape.triangles.size() * sizeof(std::uint32_t)),
                        shape.triangles.data(), GL_STATIC_DRAW);
        shape.orderSent = true;
    }
}

void
Renderer::drawItem(const Item& item, const Scene& scene, const Turn& view, const Vec3& eye, bool complete)
{
    Shape* shape = nullptr;
    if (item.shade != Shade::Glow) {
        const auto found = shapes_.find(item.shape);
        if (found == shapes_.end()) {
            return;
        }
        shape = &found->second;
        send(*shape);
    } else {
        gl.glBindVertexArray(none_);
    }
    const QString& file = item.picture == Picture::Body ? scene.bodyPicture : scene.starsPicture;
    const GLuint texture = item.picture == Picture::None ? 0 : picture(item.picture, file);
    Program& with = program(item.shade);
    gl.glUseProgram(with.id);
    const auto number = [&](const char* name, double value) {
        gl.glUniform1f(place(with, name), static_cast<float>(value));
    };
    const auto pair = [&](const char* name, double a, double b) {
        gl.glUniform2f(place(with, name), static_cast<float>(a), static_cast<float>(b));
    };
    const auto vector = [&](const char* name, const Vec3& v) {
        gl.glUniform3f(place(with, name), static_cast<float>(v.x), static_cast<float>(v.y), static_cast<float>(v.z));
    };
    const Turn turn = view * item.place.turn;
    gl.glUniformMatrix3fv(place(with, "turn"), 1, GL_FALSE, columns(turn, item.place.scale).data());
    gl.glUniformMatrix3fv(place(with, "normalTurn"), 1, GL_FALSE, columns(turn, 1.0).data());
    const Vec3 from = item.place.inside(eye);
    const Vec3 coarse{static_cast<float>(from.x), static_cast<float>(from.y), static_cast<float>(from.z)};
    vector("eye", coarse);
    vector("eyeRemainder", from - coarse);
    const double height = 1.0 / std::tan(scene.camera.fieldOfView * std::numbers::pi / 360.0);
    pair("lens", height * scene.pixels.height() / scene.pixels.width(), height);
    pair("disc", item.sizePx / scene.pixels.width(), item.sizePx / scene.pixels.height());
    number("dotPx", item.sizePx);
    number("nearest", kNearest);
    const double level = scene.camera.parallel ? length(scene.camera.position - scene.camera.target) : 0.0;
    number("level", level);
    pair("reach", scene.camera.parallel ? 2.0 * scene.camera.farthest : 0.0, level);
    pair("pixels", scene.pixels.width(), scene.pixels.height());
    vector("lighting", item.lighting);
    number("sunlight", item.sunlight);
    gl.glUniform1i(place(with, "mark"), static_cast<int>(item.dot));
    gl.glUniform4f(place(with, "colour"), item.colour[0], item.colour[1], item.colour[2], item.colour[3]);
    gl.glUniform1i(place(with, "ownColours"), item.ownColours ? 1 : 0);
    gl.glUniform1i(place(with, "textured"), texture != 0 ? 1 : 0);
    gl.glUniform1i(place(with, "picture"), 0);
    vector("light", view * scene.light);
    pair("dash", item.dash, item.gap);
    number("before", item.before);
    gl.glUniform4f(place(with, "window"), 0.0F, 0.0F, 1.0F, 1.0F);
    pair("depth", kDepthFine, 1.0 / std::log2(1.0 + kDepthFine * scene.camera.farthest));
    gl.glActiveTexture(GL_TEXTURE0);
    gl.glBindTexture(GL_TEXTURE_2D, texture);

    const bool behindAll = item.shade == Shade::Sky;
    const bool adds = item.shade == Shade::Rim || item.shade == Shade::Glow;
    const bool clear = adds || item.shade == Shade::Dots || item.colour[3] < 1.0F;
    (behindAll ? gl.glDisable : gl.glEnable)(GL_DEPTH_TEST);
    gl.glDepthMask(item.solid && !behindAll && !adds ? GL_TRUE : GL_FALSE);
    (clear ? gl.glEnable : gl.glDisable)(GL_BLEND);
    gl.glBlendFunc(GL_SRC_ALPHA, adds ? GL_ONE : GL_ONE_MINUS_SRC_ALPHA);

    (item.layer > 0 ? gl.glEnable : gl.glDisable)(GL_STENCIL_TEST);
    if (item.layer > 0) { // where this layer has been drawn already, nothing more
        gl.glStencilFunc(GL_NOTEQUAL, item.layer, 0xFF);
        gl.glStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE);
    }

    if (item.picture == Picture::Body && texture != 0 && globe_.open(scene.bodySquares)) {
        const GlobeView from{item.place.inside(eye), turn, height * scene.pixels.height() / scene.pixels.width(), height,
                             level, scene.pixels.height(), scene.bodyRadius, scene.bodyFlattening};
        const int whole = std::max(0, static_cast<int>(std::lround(std::log2(pictureSize(Picture::Body).height() / 512.0))));
        globe_.look(from, whole, scene.reduced, complete);
        globe_.draw(place(with, "window"), texture);
        return;
    }
    if (shape == nullptr) {
        gl.glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        return;
    }
    const bool edges = item.form == Form::Edges;
    const GLenum mode = item.form == Form::Line     ? GL_LINE_STRIP
                        : item.form == Form::Loop   ? GL_LINE_LOOP
                        : item.form == Form::Points ? GL_POINTS
                                                    : GL_TRIANGLES;
    if (edges) {
        gl.glPolygonMode(GL_FRONT_AND_BACK, GL_LINE);
    }
    if (!shape->triangles.empty()) {
        gl.glDrawElements(mode, static_cast<GLsizei>(shape->triangles.size()), GL_UNSIGNED_INT, nullptr);
    } else {
        const auto points = static_cast<int>(shape->values[0].size() / 3);
        const int count = item.count < 0 ? points - item.first : std::min(item.count, points - item.first);
        if (count > 0) {
            gl.glDrawArrays(mode, item.first, count);
        }
    }
    if (edges) {
        gl.glPolygonMode(GL_FRONT_AND_BACK, GL_FILL);
    }
}

QImage
Renderer::draw(const Scene& scene, bool complete)
{
    if (scene.pixels.isEmpty() || !start() || !target(scene.pixels, scene.samples)) {
        return {};
    }
    const int width = scene.pixels.width(), height = scene.pixels.height();
    gl.glBindFramebuffer(GL_FRAMEBUFFER, drawn_);
    gl.glViewport(0, 0, width, height);
    gl.glDepthMask(GL_TRUE);
    gl.glClearColor(static_cast<float>(scene.background.redF()), static_cast<float>(scene.background.greenF()),
                    static_cast<float>(scene.background.blueF()), 1.0F);
    gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT);
    const Turn view = scene.camera.axes().back();
    Vec3 eye = scene.origin + scene.camera.position;
    if (scene.camera.parallel) { // from so far that nothing is behind it
        eye = eye + scene.camera.axes() * Vec3{0.0, 0.0, scene.camera.farthest};
    }
    for (const Item& item : scene.items) {
        drawItem(item, scene, view, eye, complete);
    }
    gl.glBindVertexArray(0);
    gl.glBindFramebuffer(GL_READ_FRAMEBUFFER, drawn_);
    gl.glBindFramebuffer(GL_DRAW_FRAMEBUFFER, read_);
    gl.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, GL_COLOR_BUFFER_BIT, GL_NEAREST);
    gl.glBindFramebuffer(GL_READ_FRAMEBUFFER, read_);
    QImage picture(width, height, QImage::Format_RGB32); // drawn upside down, so its first row is the top one
    gl.glReadPixels(0, 0, width, height, GL_BGRA, GL_UNSIGNED_INT_8_8_8_8_REV, picture.bits());
    const GLenum error = gl.glGetError();
    if (error == 0x0507) { // GL_CONTEXT_LOST
        started_ = false;
        return {};
    }
    if (error != GL_NO_ERROR && fault_.isEmpty()) {
        fault_ = QStringLiteral("OpenGL error 0x%1").arg(error, 0, 16);
    }
    return picture;
}

} // namespace sms
