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
// The OpenGL of the 3D views: a context that belongs to no window, and the functions of OpenGL 3.3 it gives. The
// pictures are read back and drawn like any other (decision CPP-9), so a view needs no window of a special kind,
// and works where there is no screen at all.

#pragma once

#include <QString>
#include <qopengl.h>

#include <memory>

class QThread;

// Every function the renderer calls. The first list is in <GL/gl.h> on every system, the second in <GL/glext.h>.
// clang-format off
#define SMS_GL_1(use) \
    use(glBindTexture) use(glBlendFunc) use(glClear) use(glClearColor) use(glDeleteTextures) use(glDepthMask) \
    use(glDisable) use(glDrawArrays) use(glDrawElements) use(glEnable) use(glGenTextures) use(glGetError) \
    use(glGetIntegerv) use(glGetString) use(glPixelStorei) use(glPolygonMode) use(glReadPixels) use(glStencilFunc) \
    use(glStencilOp) use(glTexImage2D) use(glTexParameteri) use(glViewport)
#define SMS_GL_3(use) \
    use(glActiveTexture, ACTIVETEXTURE) use(glAttachShader, ATTACHSHADER) use(glBindBuffer, BINDBUFFER) \
    use(glBindFramebuffer, BINDFRAMEBUFFER) use(glBindRenderbuffer, BINDRENDERBUFFER) \
    use(glBindVertexArray, BINDVERTEXARRAY) use(glBlitFramebuffer, BLITFRAMEBUFFER) \
    use(glBlendFuncSeparate, BLENDFUNCSEPARATE) use(glBufferData, BUFFERDATA) use(glBufferSubData, BUFFERSUBDATA) \
    use(glCompileShader, COMPILESHADER) use(glCreateProgram, CREATEPROGRAM) use(glCreateShader, CREATESHADER) \
    use(glDeleteBuffers, DELETEBUFFERS) use(glDeleteFramebuffers, DELETEFRAMEBUFFERS) \
    use(glDeleteRenderbuffers, DELETERENDERBUFFERS) use(glDeleteShader, DELETESHADER) \
    use(glDeleteVertexArrays, DELETEVERTEXARRAYS) use(glDisableVertexAttribArray, DISABLEVERTEXATTRIBARRAY) \
    use(glEnableVertexAttribArray, ENABLEVERTEXATTRIBARRAY) use(glFramebufferRenderbuffer, FRAMEBUFFERRENDERBUFFER) \
    use(glCheckFramebufferStatus, CHECKFRAMEBUFFERSTATUS) use(glGenBuffers, GENBUFFERS) \
    use(glGenFramebuffers, GENFRAMEBUFFERS) use(glGenRenderbuffers, GENRENDERBUFFERS) \
    use(glGenVertexArrays, GENVERTEXARRAYS) use(glGenerateMipmap, GENERATEMIPMAP) \
    use(glGetProgramInfoLog, GETPROGRAMINFOLOG) use(glGetProgramiv, GETPROGRAMIV) \
    use(glGetShaderInfoLog, GETSHADERINFOLOG) use(glGetShaderiv, GETSHADERIV) \
    use(glGetUniformLocation, GETUNIFORMLOCATION) use(glLinkProgram, LINKPROGRAM) \
    use(glRenderbufferStorageMultisample, RENDERBUFFERSTORAGEMULTISAMPLE) use(glShaderSource, SHADERSOURCE) \
    use(glUniform1f, UNIFORM1F) use(glUniform1i, UNIFORM1I) use(glUniform2f, UNIFORM2F) use(glUniform3f, UNIFORM3F) \
    use(glUniform4f, UNIFORM4F) use(glUniformMatrix3fv, UNIFORMMATRIX3FV) use(glUseProgram, USEPROGRAM) \
    use(glVertexAttrib3f, VERTEXATTRIB3F) use(glVertexAttribPointer, VERTEXATTRIBPOINTER)
// clang-format on

namespace sms {

struct Gl
{
#define SMS_GL_MEMBER(name) decltype(&::name) name = nullptr;
    SMS_GL_1(SMS_GL_MEMBER)
#undef SMS_GL_MEMBER
#define SMS_GL_MEMBER(name, type) PFNGL##type##PROC name = nullptr;
    SMS_GL_3(SMS_GL_MEMBER)
#undef SMS_GL_MEMBER
};

class GlContext
{
  public:
    /// OpenGL 3.3 from the screen's system or, where that has none, from EGL without a screen. Null, with the reason
    /// in `why`, where the computer has neither. Call it on the window's thread; draw in any one thread.
    static std::unique_ptr<GlContext> make(QString* why);
    virtual ~GlContext() = default;
    GlContext() = default;
    GlContext(const GlContext&) = delete;
    GlContext& operator=(const GlContext&) = delete;

    /// Takes the context into the calling thread and loads the functions. False: it is lost.
    bool take();
    /// Lets go of it, so that another thread can take or delete it.
    virtual void release() = 0;
    /// Before another thread takes it: a context of Qt's belongs to one thread.
    virtual void giveTo(QThread* thread) = 0;

    Gl gl;
    QString renderer; ///< "llvmpipe (LLVM 20.1.2, 256 bits)"
    /// Whether the processor draws, not a graphics card.
    bool software() const;

  protected:
    virtual bool current() = 0;
    virtual QFunctionPointer function(const char* name) = 0;
};

} // namespace sms
