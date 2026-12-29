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

#include "scene_thread.h"

#include <QElapsedTimer>

#include <iterator>

namespace sms {

SceneThread::SceneThread(std::unique_ptr<GlContext> context, QObject* receiver,
                         std::function<void(const Drawn&)> done, std::function<void()> arrived)
  : context_(std::move(context)), receiver_(receiver), done_(std::move(done)), arrived_(std::move(arrived))
{
    context_->giveTo(this);
    start();
}

SceneThread::~SceneThread()
{
    {
        const QMutexLocker lock(&guard_);
        stop_ = true;
        wake_.wakeAll();
    }
    wait();
}

void
SceneThread::give(Scene scene, bool waited)
{
    const QMutexLocker lock(&guard_);
    if (next_) {
        scene.changes.insert(scene.changes.begin(), std::make_move_iterator(next_->changes.begin()),
                             std::make_move_iterator(next_->changes.end()));
        scene.dropped.insert(scene.dropped.begin(), next_->dropped.begin(), next_->dropped.end());
    }
    next_ = std::move(scene);
    wanted_ = wanted_ || waited;
    answer_.reset();
    wake_.wakeAll();
}

void
SceneThread::post(Scene scene)
{
    give(std::move(scene), false);
}

QImage
SceneThread::drawNow(Scene scene)
{
    give(std::move(scene), true);
    QMutexLocker lock(&guard_);
    while (!answer_) {
        finished_.wait(&guard_);
    }
    return *std::exchange(answer_, std::nullopt);
}

void
SceneThread::run()
{
    {
        Renderer renderer(*context_, [this] {
            if (arrived_) {
                QMetaObject::invokeMethod(receiver_, arrived_, Qt::QueuedConnection);
            }
        });
        QMutexLocker lock(&guard_);
        while (true) {
            while (!next_ && !stop_) {
                wake_.wait(&guard_);
            }
            if (stop_) {
                break;
            }
            const Scene scene = std::move(*std::exchange(next_, std::nullopt));
            const bool waited = std::exchange(wanted_, false);
            lock.unlock();
            QElapsedTimer clock;
            clock.start();
            renderer.change(scene.changes, scene.dropped);
            Drawn drawn{renderer.draw(scene, waited), scene.number, 0.0, {}, renderer.fault(),
                        renderer.pictureSize(Picture::Body), renderer.pictureSize(Picture::Stars),
                        renderer.globe()};
            drawn.renderer = renderer.name();
            drawn.tookMs = static_cast<double>(clock.nsecsElapsed()) / 1.0e6;
            if (!waited) {
                QMetaObject::invokeMethod(receiver_, [done = done_, drawn] { done(drawn); }, Qt::QueuedConnection);
            }
            lock.relock();
            if (waited) {
                answer_ = drawn.picture;
                finished_.wakeAll();
            }
        }
    }
    context_->giveTo(thread()); // it ends where it began, with its surface
}

} // namespace sms
