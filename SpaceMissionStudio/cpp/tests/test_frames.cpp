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
#include <QTest>
#include <QtEndian>

#include <cmath>

namespace {

QByteArray
bytesOf(const std::vector<double>& values)
{
    QByteArray bytes(static_cast<qsizetype>(8 * values.size()), Qt::Uninitialized);
    qToLittleEndian<double>(values.data(), static_cast<qsizetype>(values.size()), bytes.data());
    return bytes;
}

QJsonObject
headOf(int rows)
{
    return {{"event", "finished"},
            {"series",
             QJsonArray{QJsonObject{
                 {"name", "sat.v"}, {"units", "m/s"}, {"columns", QJsonArray{"x", "y"}}, {"from", 4}, {"rows", rows}}}}};
}

} // namespace

class TestFrames : public QObject
{
    Q_OBJECT

  private slots:
    void framesComeWholeFromAnyPieces()
    {
        const QByteArray bytes = sms::packFrame({{"event", "ready"}}) + sms::packFrame({{"n", 2}}, "body");
        sms::FrameReader reader;
        std::vector<sms::Frame> found;
        for (const char byte : bytes) { // the worst case: one byte at a time
            reader.feed(QByteArray(1, byte));
            while (auto frame = reader.next()) {
                found.push_back(*frame);
            }
        }
        QCOMPARE(found.size(), std::size_t{2});
        QCOMPARE(found[0].head.value("event").toString(), "ready");
        QCOMPARE(found[1].body, "body");
    }

    void numbersArriveBitForBit()
    {
        const std::vector<double> sent{0.0, 10.0, 0.1, -0.0, 1.0 / 3.0, 5e-324};
        const auto series = sms::readSeries({headOf(2), bytesOf(sent)});
        QCOMPARE(series.size(), std::size_t{1});
        QCOMPARE(series[0].from, 4);
        QVERIFY((series[0].time_s == std::vector<double>{0.0, 10.0}));
        QVERIFY((series[0].data[0] == std::vector<double>{0.1, 1.0 / 3.0}));
        QVERIFY(series[0].data[1][1] == 5e-324);
        QVERIFY(std::signbit(series[0].data[1][0]));
    }

    void bytesThatAreNoFrameAreRefused()
    {
        sms::FrameReader reader;
        reader.feed("Basilisk printed this into the pipe");
        QVERIFY_EXCEPTION_THROWN(reader.next(), sms::ProtocolError);
        QVERIFY_EXCEPTION_THROWN(sms::readSeries({headOf(3), bytesOf({1, 2, 3, 4, 5, 6})}), sms::ProtocolError);
    }
};

QTEST_APPLESS_MAIN(TestFrames)
#include "test_frames.moc"
