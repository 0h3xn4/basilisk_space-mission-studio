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

// The messages between a window and its engine host (spacemissionstudio/engine_host.py describes them).

#pragma once

#include <QByteArray>
#include <QJsonObject>
#include <QString>
#include <QStringList>

#include <optional>
#include <stdexcept>
#include <vector>

namespace sms {

/// The bytes received are not a frame of the protocol.
class ProtocolError : public std::runtime_error
{
  public:
    using std::runtime_error::runtime_error;
};

struct Frame
{
    QJsonObject head;
    QByteArray body;
};

/// The bytes of one frame.
QByteArray
packFrame(const QJsonObject& head, const QByteArray& body = {});

/// Puts the frames together from the pieces in which a pipe delivers them.
class FrameReader
{
  public:
    void feed(const QByteArray& bytes);
    /// The next whole frame, or nothing yet. Throws ProtocolError.
    std::optional<Frame> next();

  private:
    QByteArray waiting_;
    qsizetype read_ = 0;
};

/// One named time history of a run (engine/results.py, TimeSeries).
struct Series
{
    QString name;
    QString units;
    QStringList columns;
    qsizetype from = 0;                    ///< the run's index of the first sample held here
    std::vector<double> time_s;            ///< [s] since the scenario's epoch
    std::vector<std::vector<double>> data; ///< one vector per column
};

/// The series of a frame, from its head's list and its body. Throws ProtocolError.
std::vector<Series>
readSeries(const Frame& frame);

} // namespace sms
