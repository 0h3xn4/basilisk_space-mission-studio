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

#include "frames.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QtEndian>

#include <cstring>

namespace sms {

namespace {

constexpr qsizetype kLengths = 16;                       // [byte] the two lengths before each head
constexpr quint64 kMaxHead = 256ULL * 1024 * 1024;       // [byte] a longer head is not one of ours
constexpr quint64 kMaxBody = 64ULL * 1024 * 1024 * 1024; // [byte]

double
readDouble(const char* from)
{
    const auto bits = qFromLittleEndian<quint64>(from);
    double value;
    std::memcpy(&value, &bits, sizeof value);
    return value;
}

} // namespace

QByteArray
packFrame(const QJsonObject& head, const QByteArray& body)
{
    const QByteArray text = QJsonDocument(head).toJson(QJsonDocument::Compact);
    QByteArray frame(kLengths, Qt::Uninitialized);
    qToLittleEndian<quint64>(static_cast<quint64>(text.size()), frame.data());
    qToLittleEndian<quint64>(static_cast<quint64>(body.size()), frame.data() + 8);
    return frame + text + body;
}

void
FrameReader::feed(const QByteArray& bytes)
{
    if (read_ > 0) { // drop what next() has taken, once per piece and not once per frame
        waiting_.remove(0, read_);
        read_ = 0;
    }
    waiting_ += bytes;
}

std::optional<Frame>
FrameReader::next()
{
    const qsizetype held = waiting_.size() - read_;
    if (held < kLengths) {
        return std::nullopt;
    }
    const char* start = waiting_.constData() + read_;
    const auto headBytes = qFromLittleEndian<quint64>(start);
    const auto bodyBytes = qFromLittleEndian<quint64>(start + 8);
    if (headBytes > kMaxHead || bodyBytes > kMaxBody) {
        throw ProtocolError("the engine host sent bytes that are not a message");
    }
    const auto whole = kLengths + static_cast<qsizetype>(headBytes) + static_cast<qsizetype>(bodyBytes);
    if (held < whole) {
        waiting_.reserve(read_ + whole);
        return std::nullopt;
    }
    Frame frame;
    const auto json = QJsonDocument::fromJson(
        QByteArray::fromRawData(start + kLengths, static_cast<qsizetype>(headBytes)));
    if (!json.isObject()) {
        throw ProtocolError("the engine host sent a head that is not a JSON object");
    }
    frame.head = json.object();
    frame.body = QByteArray(start + kLengths + headBytes, static_cast<qsizetype>(bodyBytes));
    read_ += whole;
    return frame;
}

std::vector<Series>
readSeries(const Frame& frame)
{
    std::vector<Series> found;
    const char* at = frame.body.constData();
    qint64 left = frame.body.size() / 8;
    const QJsonArray listed = frame.head.value(u"series").toArray();
    found.reserve(static_cast<std::size_t>(listed.size()));
    for (const QJsonValue& entry : listed) {
        const QJsonObject described = entry.toObject();
        Series series;
        series.name = described.value(u"name").toString();
        series.units = described.value(u"units").toString();
        series.from = static_cast<qsizetype>(described.value(u"from").toInteger());
        for (const QJsonValue& column : described.value(u"columns").toArray()) {
            series.columns << column.toString();
        }
        const qint64 rows = described.value(u"rows").toInteger(-1);
        const qint64 columns = series.columns.size();
        if (rows < 0 || rows > left || rows * (columns + 1) > left) {
            throw ProtocolError("the engine host sent fewer numbers than it listed");
        }
        left -= rows * (columns + 1);
        series.time_s.resize(static_cast<std::size_t>(rows));
        for (double& t : series.time_s) {
            t = readDouble(at);
            at += 8;
        }
        series.data.assign(static_cast<std::size_t>(columns), std::vector<double>(static_cast<std::size_t>(rows)));
        for (std::size_t row = 0; row < static_cast<std::size_t>(rows); ++row) {
            for (auto& column : series.data) {
                column[row] = readDouble(at);
                at += 8;
            }
        }
        found.push_back(std::move(series));
    }
    return found;
}

} // namespace sms
