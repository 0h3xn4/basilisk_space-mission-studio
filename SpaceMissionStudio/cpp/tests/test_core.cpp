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

#include "decimation.h"
#include "sms_core.h"

#include <QTest>

#include <algorithm>
#include <cmath>
#include <limits>

class TestCore : public QObject
{
    Q_OBJECT

  private slots:
    void aShortLineIsDrawnWhole()
    {
        const std::vector<double> values(10, 1.0);
        QCOMPARE(sms::displayIndices(values, 10).size(), std::size_t{10});
        QVERIFY(sms::displayIndices({}, 10).empty());
    }

    void aSpikeInALongLineIsKept()
    {
        std::vector<double> values(100000);
        for (std::size_t i = 0; i < values.size(); ++i) {
            values[i] = std::sin(1.0e-3 * static_cast<double>(i));
        }
        values[54321] = 9.0;
        values[54322] = -9.0;
        const auto keep = sms::displayIndices(values, 1000);
        QVERIFY(keep.size() <= 1000);
        QCOMPARE(keep.front(), 0);
        QCOMPARE(keep.back(), 99999);
        QVERIFY(std::is_sorted(keep.begin(), keep.end()));
        QVERIFY(std::binary_search(keep.begin(), keep.end(), 54321));
        QVERIFY(std::binary_search(keep.begin(), keep.end(), 54322));
    }

    void valuesThatAreNoNumbersAreNeverAnExtreme()
    {
        std::vector<double> values(1000, 0.0);
        values[500] = std::numeric_limits<double>::infinity();
        values[501] = std::numeric_limits<double>::quiet_NaN();
        values[502] = 3.0;
        const auto keep = sms::displayIndices(values, 12);
        QVERIFY(std::binary_search(keep.begin(), keep.end(), 502));
        QVERIFY(!std::binary_search(keep.begin(), keep.end(), 501));
    }

    void theCInterfaceRefusesWrongArguments()
    {
        QCOMPARE(sms_core_abi(), 1);
        std::int64_t kept = -5;
        QCOMPARE(sms_display_indices(nullptr, 3, 10, nullptr, &kept), -1);
        QCOMPARE(sms_display_indices(nullptr, 0, 10, nullptr, &kept), 0);
        QCOMPARE(kept, 0);
    }
};

QTEST_APPLESS_MAIN(TestCore)
#include "test_core.moc"
