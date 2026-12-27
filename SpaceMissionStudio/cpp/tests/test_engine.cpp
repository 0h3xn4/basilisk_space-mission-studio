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

// Real runs in Basilisk, through its own Python in a process of its own.

#include "engine_fixtures.h"

#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>

using namespace sms;
using namespace sms::fixtures;

class TestEngine : public QObject
{
    Q_OBJECT

  private slots:
    /// Against the fingerprint that the Python suite compares with (tests/test_golden_outputs.py). That every
    /// number is the app's own, bit for bit and for more kinds of run, is tested in tests/test_engine_host.py.
    void aTemplateGivesItsStoredResults()
    {
        const QString stem = "01_two_body_circular_orbit";
        QTemporaryDir folder;
        EngineProcess engineProcess(engine());
        QSignalSpy finished(&engineProcess, &EngineProcess::finished);
        QSignalSpy failed(&engineProcess, &EngineProcess::failed);
        engineProcess.run(flying(stem, 0.25, folder.path())); // golden_capture.SPAN_DAYS
        QTRY_VERIFY_WITH_TIMEOUT(finished.size() + failed.size() == 1, 240000);
        QVERIFY2(failed.isEmpty(), failed.isEmpty() ? "" : qPrintable(failed[0][1].toString()));
        const auto result = finished[0][1].value<RunResultPtr>();
        QVERIFY(!result->cancelled);
        const QStringList found = differences(*result, stem, 1.0e-6);
        QVERIFY2(found.isEmpty(), qPrintable(found.join('\n')));
    }

    void theLiveSamplesAreTheFinalOnes()
    {
        QTemporaryDir folder;
        EngineProcess engineProcess(engine());
        QSignalSpy finished(&engineProcess, &EngineProcess::finished);
        std::vector<double> seen;
        double last = 0.0;
        connect(&engineProcess, &EngineProcess::progress, &engineProcess, [&](int, double fraction, const SeriesList& grown) {
            QVERIFY(fraction >= last);
            last = fraction;
            for (const Series& series : *grown) {
                QCOMPARE(series.name, "sat-1.position_N");
                QCOMPARE(series.from, static_cast<qsizetype>(seen.size()));
                seen.insert(seen.end(), series.data[0].begin(), series.data[0].end());
            }
        });
        engineProcess.run(flying("01_two_body_circular_orbit", 0.25, folder.path()), {"sat-1.position_N"});
        QTRY_COMPARE_WITH_TIMEOUT(finished.size(), 1, 240000);
        QTRY_COMPARE(last, 1.0); // a spy counts in the thread that sends; this test's own function runs a little later
        QVERIFY(finished[0][1].value<RunResultPtr>()->find("sat-1.position_N")->data[0] == seen);
    }

    void cancelKeepsTheResultsSoFar()
    {
        QTemporaryDir folder;
        EngineProcess engineProcess(engine());
        QSignalSpy progress(&engineProcess, &EngineProcess::progress);
        QSignalSpy finished(&engineProcess, &EngineProcess::finished);
        engineProcess.run(flying("02_elliptical_orbit_with_perturbations", 5.0, folder.path()));
        QTRY_VERIFY_WITH_TIMEOUT(!progress.isEmpty(), 240000);
        engineProcess.cancel();
        QTRY_COMPARE_WITH_TIMEOUT(finished.size(), 1, 60000);
        const auto result = finished[0][1].value<RunResultPtr>();
        QVERIFY(result->cancelled);
        QVERIFY(!result->series.empty());
        QVERIFY(result->series[0].time_s.back() < 5.0 * 86400.0);
    }

    void aWrongScenarioFailsWithTheReasonAndTheNextRunWorks()
    {
        QTemporaryDir folder;
        const QString wrong = folder.filePath("wrong.json");
        QFile file(wrong);
        QVERIFY(file.open(QIODevice::WriteOnly));
        file.write(R"({"name": "no spacecraft"})");
        file.close();
        EngineProcess engineProcess(engine());
        QSignalSpy finished(&engineProcess, &EngineProcess::finished);
        QSignalSpy failed(&engineProcess, &EngineProcess::failed);
        engineProcess.run(wrong);
        QTRY_COMPARE_WITH_TIMEOUT(failed.size(), 1, 240000);
        QVERIFY(!failed[0][1].toString().isEmpty());
        engineProcess.run(flying("01_two_body_circular_orbit", 0.01, folder.path()));
        QTRY_COMPARE_WITH_TIMEOUT(finished.size(), 1, 240000);
    }

    void aMissingPythonIsReported()
    {
        EngineProcess engineProcess({"no-such-python", {}});
        QSignalSpy failed(&engineProcess, &EngineProcess::failed);
        engineProcess.run(templatePath("01_two_body_circular_orbit"));
        QTRY_COMPARE_WITH_TIMEOUT(failed.size(), 1, 30000);
        QVERIFY(failed[0][1].toString().contains("no-such-python"));
    }

    void closingTheWindowEndsARunAtOnce()
    {
        QTemporaryDir folder;
        QElapsedTimer timer;
        {
            EngineProcess engineProcess(engine());
            QSignalSpy progress(&engineProcess, &EngineProcess::progress);
            engineProcess.run(flying("02_elliptical_orbit_with_perturbations", 5.0, folder.path()));
            QTRY_VERIFY_WITH_TIMEOUT(!progress.isEmpty(), 240000);
            timer.start();
        }
        QVERIFY2(timer.elapsed() < 6000, qPrintable(QString::number(timer.elapsed())));
    }
};

QTEST_GUILESS_MAIN(TestEngine)
#include "test_engine.moc"
