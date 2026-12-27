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

#include "engine_process.h"

#include <QDir>
#include <QJsonArray>
#include <QProcess>

#include <utility>

namespace sms {

namespace {

constexpr int kProtocol = 1;
constexpr int kStopWait = 3000; // [ms] how long an asked host has to end before it is killed

} // namespace

const Series*
RunResult::find(const QString& name) const
{
    for (const Series& one : series) {
        if (one.name == name) {
            return &one;
        }
    }
    return nullptr;
}

EngineCommand
EngineCommand::fromEnvironment()
{
#ifdef Q_OS_WIN
    const QString fallback = QStringLiteral("python");
#else
    const QString fallback = QStringLiteral("python3");
#endif
    return {qEnvironmentVariable("SMS_ENGINE_PYTHON", fallback), qEnvironmentVariable("SMS_ENGINE_PYTHONPATH")};
}

/// The process and its pipe; lives in EngineProcess's thread.
class EngineProcess::Link : public QObject
{
  public:
    Link(EngineCommand command, EngineProcess* owner)
      : command_(std::move(command))
      , owner_(owner)
    {
    }

    void run(int number, const QString& path, const QStringList& live)
    {
        run_ = number; // before start(): on Windows a missing Python is reported in there
        start();
        send({{QStringLiteral("op"), QStringLiteral("run")},
              {QStringLiteral("id"), number},
              {QStringLiteral("path"), path},
              {QStringLiteral("live"), QJsonArray::fromStringList(live)}});
    }

    void cancel() { send({{QStringLiteral("op"), QStringLiteral("cancel")}}); }

    void stop()
    {
        if (process_ == nullptr) {
            return;
        }
        process_->disconnect(this);
        if (process_->state() != QProcess::NotRunning) {
            process_->closeWriteChannel(); // the end of its input ends the host, also in the middle of a run
            if (!process_->waitForFinished(kStopWait)) {
                process_->kill();
                process_->waitForFinished(kStopWait);
            }
        }
        delete process_;
        process_ = nullptr;
    }

  private:
    void start()
    {
        if (process_ != nullptr && process_->state() != QProcess::NotRunning) {
            return;
        }
        delete process_;
        reader_ = {};
        process_ = new QProcess(this);
        auto environment = QProcessEnvironment::systemEnvironment();
        if (!command_.pythonPath.isEmpty()) {
            const QString before = environment.value(QStringLiteral("PYTHONPATH"));
            environment.insert(QStringLiteral("PYTHONPATH"),
                               before.isEmpty() ? command_.pythonPath
                                                : command_.pythonPath + QDir::listSeparator() + before);
        }
        environment.insert(QStringLiteral("PYTHONUTF8"), QStringLiteral("1"));
        environment.insert(QStringLiteral("PYTHONUNBUFFERED"), QStringLiteral("1"));
        process_->setProcessEnvironment(environment);
        connect(process_, &QProcess::readyReadStandardOutput, this, &Link::read);
        connect(process_, &QProcess::readyReadStandardError, this, [this] {
            last_ = QString::fromUtf8(process_->readAllStandardError());
            emit owner_->printed(last_);
        });
        connect(process_, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) {
                fail(tr("Python could not be started: %1 (%2)").arg(process_->errorString(), command_.python));
            }
        });
        connect(process_, &QProcess::finished, this, [this](int code, QProcess::ExitStatus status) {
            read();
            const QString how = status == QProcess::CrashExit ? tr("it crashed") : tr("exit code %1").arg(code);
            fail(tr("The simulation process ended during the run (%1). %2").arg(how, last_.trimmed()).trimmed());
        });
        process_->start(command_.python,
                        {QStringLiteral("-m"), QStringLiteral("spacemissionstudio.engine_host")},
                        QIODevice::ReadWrite | QIODevice::Unbuffered);
    }

    void send(const QJsonObject& head)
    {
        if (process_ != nullptr && process_->state() != QProcess::NotRunning) {
            process_->write(packFrame(head));
        }
    }

    void fail(const QString& message)
    {
        if (run_ != 0) {
            const int number = std::exchange(run_, 0);
            emit owner_->failed(number, message);
        }
    }

    void read()
    {
        reader_.feed(process_->readAllStandardOutput());
        try {
            while (const auto frame = reader_.next()) {
                handle(*frame);
            }
        } catch (const ProtocolError& error) {
            fail(QString::fromUtf8(error.what()));
            stop();
        }
    }

    void handle(const Frame& frame)
    {
        const QString event = frame.head.value(u"event").toString();
        const int number = frame.head.value(u"id").toInt();
        if (event == u"ready") {
            if (frame.head.value(u"protocol").toInt() != kProtocol) {
                throw ProtocolError("the engine host speaks another version of the protocol");
            }
        } else if (event == u"phase") {
            emit owner_->phase(number, frame.head.value(u"text").toString());
        } else if (event == u"progress") {
            emit owner_->progress(number, frame.head.value(u"fraction").toDouble(),
                                  std::make_shared<const std::vector<Series>>(readSeries(frame)));
        } else if (event == u"finished") {
            auto result = std::make_shared<RunResult>();
            result->series = readSeries(frame);
            result->cancelled = frame.head.value(u"cancelled").toBool();
            for (const QJsonValue& warning : frame.head.value(u"warnings").toArray()) {
                result->warnings << warning.toString();
            }
            run_ = 0;
            emit owner_->finished(number, result);
        } else if (event == u"failed") {
            fail(frame.head.value(u"message").toString());
        }
    }

    EngineCommand command_;
    EngineProcess* owner_;
    QProcess* process_ = nullptr;
    FrameReader reader_;
    QString last_; // what the host printed last, for the message when it ends
    int run_ = 0;  // the run in flight, 0 for none
};

EngineProcess::EngineProcess(EngineCommand command, QObject* parent)
  : QObject(parent)
  , link_(new Link(std::move(command), this))
{
    qRegisterMetaType<RunResultPtr>();
    qRegisterMetaType<SeriesList>();
    thread_.setObjectName(QStringLiteral("engine-process"));
    link_->moveToThread(&thread_);
    thread_.start();
}

EngineProcess::~EngineProcess()
{
    QMetaObject::invokeMethod(link_, [this] { link_->stop(); }, Qt::BlockingQueuedConnection);
    thread_.quit();
    thread_.wait();
    delete link_;
}

int
EngineProcess::run(const QString& path, const QStringList& live)
{
    const int number = ++runs_;
    QMetaObject::invokeMethod(link_, [this, number, path, live] { link_->run(number, path, live); });
    return number;
}

void
EngineProcess::cancel()
{
    QMetaObject::invokeMethod(link_, [this] { link_->cancel(); });
}

} // namespace sms
