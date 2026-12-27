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

// The window as a user meets it, with a real run in Basilisk.

#include "engine_fixtures.h"
#include "run_window.h"
#include "time_plot.h"

#include <QLabel>
#include <QListWidget>
#include <QPushButton>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>

using namespace sms;
using namespace sms::fixtures;

class TestWindow : public QObject
{
    Q_OBJECT

  private slots:
    void aRunNeverHoldsTheWindow()
    {
        QTemporaryDir folder;
        RunWindow window(engine());
        window.show();
        QVERIFY(QTest::qWaitForWindowExposed(&window));
        // Attitude control at a short step, so many samples.
        QVERIFY(window.openScenario(flying("06_attitude_pointing_basic", 0.1, folder.path())));
        QSignalSpy ended(&window, &RunWindow::runEnded);
        HoldMeter meter;
        QTest::mouseClick(window.findChild<QPushButton*>("run"), Qt::LeftButton);
        QTRY_COMPARE_WITH_TIMEOUT(ended.size(), 1, 280000);
        auto* names = window.findChild<QListWidget*>("series");
        QVERIFY2(names->count() > 0, qPrintable(window.findChild<QLabel*>("state")->text()));
        for (int row = 0; row < names->count(); ++row) { // look at every result
            names->setCurrentRow(row);
            QTest::qWait(5);
            QVERIFY(!window.findChild<TimePlot*>()->lines().empty());
        }
        qInfo("longest hold of the window: %.1f ms, %d beyond 50 ms", meter.longest(), meter.beyond50ms());
        QVERIFY2(meter.longest() < 250.0, "the window did not answer for a quarter of a second");
        if (const QString shot = qEnvironmentVariable("SMS_SCREENSHOT"); !shot.isEmpty()) {
            names->setCurrentItem(names->findItems("sat-1.attitude_sigma_BN", Qt::MatchExactly).value(0));
            QVERIFY(window.grab().save(shot));
        }
    }

    void aFileThatIsNoScenarioIsRefused()
    {
        QTemporaryDir folder;
        RunWindow window(engine());
        QVERIFY(!window.openScenario(folder.filePath("missing.json")));
        QVERIFY(!window.findChild<QPushButton*>("run")->isEnabled());
        QVERIFY(window.findChild<QLabel*>("state")->text().contains("missing.json"));
    }
};

QTEST_MAIN(TestWindow)
#include "test_window.moc"
