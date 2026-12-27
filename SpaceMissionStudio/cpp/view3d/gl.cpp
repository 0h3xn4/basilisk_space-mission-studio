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

#include "gl.h"

#include <QGuiApplication>
#include <QLibrary>
#include <QOffscreenSurface>
#include <QOpenGLContext>
#include <QRegularExpression>
#include <QThread>

namespace sms {

namespace {

/// The screen system's own OpenGL (GLX, EGL, WGL).
class ScreenContext : public GlContext
{
  public:
    static std::unique_ptr<GlContext> make()
    {
        QSurfaceFormat format;
        format.setVersion(3, 3);
        format.setProfile(QSurfaceFormat::CoreProfile);
        auto made = std::make_unique<ScreenContext>();
        made->context_.setFormat(format);
        if (!made->context_.create() || made->context_.format().version() < std::pair(3, 3)) {
            return nullptr;
        }
        made->surface_.setFormat(made->context_.format());
        made->surface_.create();
        if (!made->surface_.isValid() || !made->current()) {
            return nullptr;
        }
        made->release();
        return made;
    }
    void release() override { context_.doneCurrent(); }
    void giveTo(QThread* thread) override { context_.moveToThread(thread); }

  protected:
    bool current() override { return context_.makeCurrent(&surface_); }
    QFunctionPointer function(const char* name) override { return context_.getProcAddress(name); }

  private:
    QOffscreenSurface surface_;
    QOpenGLContext context_;
};

#if defined(Q_OS_LINUX)

/// Mesa's OpenGL without a screen: a server, a test, a session without graphics.
class ScreenlessContext : public GlContext
{
    using Display = void*;

  public:
    ~ScreenlessContext() override
    {
        if (context_ != nullptr) {
            destroyContext_(display_, context_);
        }
        // The display stays: every view of the program has the same one, and eglTerminate would end all of them.
    }
    static std::unique_ptr<GlContext> make()
    {
        auto made = std::make_unique<ScreenlessContext>();
        return made->start() ? std::move(made) : nullptr;
    }
    void release() override { makeCurrent_(display_, nullptr, nullptr, nullptr); }
    void giveTo(QThread*) override {}

  protected:
    bool current() override { return makeCurrent_(display_, nullptr, nullptr, context_) != 0; }
    QFunctionPointer function(const char* name) override { return address_(name); }

  private:
    template<typename Function> bool find(Function& function, const char* name)
    {
        function = reinterpret_cast<Function>(library_.resolve(name));
        return function != nullptr;
    }
    bool start()
    {
        // From the EGL 1.5 specification and EGL_MESA_platform_surfaceless: their headers are not needed for this.
        constexpr int kSurfaceless = 0x31DD, kNone = 0x3038, kRenderable = 0x3040, kOpenGl = 0x0008, kSurface = 0x3033;
        constexpr unsigned kOpenGlApi = 0x30A2;
        constexpr int kMajor = 0x3098, kMinor = 0x30FB, kProfile = 0x30FD, kCore = 0x0001;
        library_.setFileNameAndVersion(QStringLiteral("EGL"), 1);
        Display (*displayOf)(unsigned, void*, const intptr_t*) = nullptr;
        unsigned (*initialise)(Display, int*, int*) = nullptr;
        unsigned (*bindApi)(unsigned) = nullptr;
        unsigned (*choose)(Display, const int*, void**, int, int*) = nullptr;
        void* (*create)(Display, void*, void*, const int*) = nullptr;
        if (!find(displayOf, "eglGetPlatformDisplay") || !find(initialise, "eglInitialize") ||
            !find(bindApi, "eglBindAPI") || !find(choose, "eglChooseConfig") || !find(create, "eglCreateContext") ||
            !find(makeCurrent_, "eglMakeCurrent") || !find(address_, "eglGetProcAddress") ||
            !find(destroyContext_, "eglDestroyContext")) {
            return false;
        }
        display_ = displayOf(kSurfaceless, nullptr, nullptr);
        if (display_ == nullptr || initialise(display_, nullptr, nullptr) == 0) {
            display_ = nullptr;
            return false;
        }
        const int wanted[] = {kSurface, 0, kRenderable, kOpenGl, kNone};
        const int version[] = {kMajor, 3, kMinor, 3, kProfile, kCore, kNone};
        void* config = nullptr;
        int found = 0;
        if (bindApi(kOpenGlApi) == 0 || choose(display_, wanted, &config, 1, &found) == 0 || found == 0) {
            return false;
        }
        context_ = create(display_, config, nullptr, version);
        if (context_ == nullptr || !current()) {
            return false;
        }
        release();
        return true;
    }

    QLibrary library_;
    Display display_ = nullptr;
    void* context_ = nullptr;
    unsigned (*makeCurrent_)(Display, void*, void*, void*) = nullptr;
    QFunctionPointer (*address_)(const char*) = nullptr;
    unsigned (*destroyContext_)(Display, void*) = nullptr;
};

#endif

} // namespace

std::unique_ptr<GlContext>
GlContext::make(QString* why)
{
    std::unique_ptr<GlContext> made = ScreenContext::make();
#if defined(Q_OS_LINUX)
    if (made == nullptr) {
        made = ScreenlessContext::make();
    }
#endif
    if (made == nullptr && why != nullptr) {
        *why = QStringLiteral("This computer could not start OpenGL 3.3, which the 3D view draws with. Update the "
                              "graphics driver, or start the app where a graphics card or software rendering is "
                              "available.");
    }
    return made;
}

bool
GlContext::take()
{
    if (!current()) {
        return false;
    }
    if (gl.glClear != nullptr) {
        return true;
    }
    bool all = true;
    const auto load = [&](auto& member, const char* name) {
        member = reinterpret_cast<std::remove_reference_t<decltype(member)>>(function(name));
        all = all && member != nullptr;
    };
#define SMS_GL_LOAD(name, ...) load(gl.name, #name);
    SMS_GL_1(SMS_GL_LOAD)
    SMS_GL_3(SMS_GL_LOAD)
#undef SMS_GL_LOAD
    if (all) {
        renderer = QString::fromLatin1(reinterpret_cast<const char*>(gl.glGetString(GL_RENDERER)));
    }
    return all;
}

bool
GlContext::software() const
{
    static const QRegularExpression names(QStringLiteral("swiftshader|llvmpipe|softpipe|software|basic render driver"),
                                          QRegularExpression::CaseInsensitiveOption);
    return names.match(renderer).hasMatch();
}

} // namespace sms
