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
// The thread that draws the 3D views. The window hands it a scene and goes on; the picture comes back when it is
// done. A slow graphics card, or none, makes the pictures fewer and never stops the window.

#pragma once

#include "renderer.h"

#include <QMutex>
#include <QThread>
#include <QWaitCondition>

#include <functional>
#include <optional>

namespace sms {

struct Drawn
{
    QImage picture; ///< null: the context was lost, or could not draw
    std::uint64_t number = 0;
    double tookMs = 0.0;
    QString renderer;
    QString fault;
    QSize body; ///< of the pictures on the globe and behind it
    QSize stars;
    Globe::Said globe;
};

class SceneThread : public QThread
{
  public:
    /// `done` is called in the thread of `receiver`, and no more once that is deleted; so is `arrived`, when a picture
    /// drawn again would show more of the body.
    SceneThread(std::unique_ptr<GlContext> context, QObject* receiver, std::function<void(const Drawn&)> done,
                std::function<void()> arrived);
    ~SceneThread() override;

    /// Draws `scene` next. A scene still waiting is not drawn any more; what it changed is kept.
    void post(Scene scene);
    /// The picture of `scene`, waited for.
    QImage drawNow(Scene scene);

  protected:
    void run() override;

  private:
    void give(Scene scene, bool waited);

    std::unique_ptr<GlContext> context_;
    QObject* receiver_;
    std::function<void(const Drawn&)> done_;
    std::function<void()> arrived_;
    QMutex guard_;
    QWaitCondition wake_;
    QWaitCondition finished_;
    std::optional<Scene> next_;
    std::optional<QImage> answer_;
    bool wanted_ = false; ///< someone waits for the answer
    bool stop_ = false;
};

} // namespace sms
