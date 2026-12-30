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
#include "field_error.h"
#include "form.h"
#include "number_field.h"
#include "number_list.h"
#include "units.h"

#include <QFormLayout>
#include <QLabel>
#include <QLineEdit>
#include <QSignalSpy>
#include <QTest>

#include <memory>
#include <numbers>

using namespace Qt::Literals::StringLiterals;
using sms::NumberField;

namespace {

/// A form as the pages make them.
struct Form
{
    QWidget page;
    QFormLayout* layout = new QFormLayout(&page);
    NumberField* length = new NumberField(0.001, 1000.0, 0.03, 3, u"m"_s);
    NumberField* angle = new NumberField(0.0, 180.0, 97.59, 4, u"deg"_s);
    NumberField* temperature = new NumberField(-100.0, 200.0, 20.0, 2, u"degC"_s);
    NumberField* period = new NumberField(0.0, 100000.0, 0.0, 0, u"ms"_s);
    NumberField* axis = new NumberField(6378.0, 1.0e6, 7000.0, 2, u"km"_s);
    QLineEdit* other = new QLineEdit;

    Form()
    {
        period->setWhole(true);
        for (NumberField* field : { length, angle, temperature, period, axis })
            layout->addRow(u"Field"_s, field);
        layout->addRow(u"Other"_s, other);
        page.show();
        QVERIFY(QTest::qWaitForWindowExposed(&page));
        page.activateWindow();
        QVERIFY(QTest::qWaitForWindowActive(&page));
    }
    NumberField* of(const QString& name)
    {
        return name == u"length" ? length : name == u"angle" ? angle : name == u"temperature" ? temperature : period;
    }
};

/// Selects the field's text and types `text` as a user does, key by key.
void
type(NumberField* field, const QString& text, bool enter = true)
{
    field->setFocus();
    field->selectAll();
    for (const QChar c : text) {
        if (c.unicode() < 128) {
            QTest::keyClick(field, c.toLatin1());
        } else {
            QKeyEvent press(QEvent::KeyPress, 0, Qt::NoModifier, QString(c));
            QApplication::sendEvent(field, &press);
        }
    }
    if (enter)
        QTest::keyClick(field, Qt::Key_Return);
}

} // namespace

class TestControls : public QObject
{
    Q_OBJECT

  private slots:
    void anExactFactorGivesTheShortestText()
    {
        QCOMPARE(sms::units::convertTyped(u"3"_s, u"ft"_s, u"m"_s).value, 0.9144);
        QCOMPARE(sms::units::convertTyped(u"12"_s, u"mm"_s, u"m"_s).value, 0.012);
        QCOMPARE(sms::units::convertTyped(u"10"_s, u"RPM"_s, u"°/s"_s).value, 60.0);
        QCOMPARE(sms::units::convertTyped(u"180"_s, u"deg"_s, u"rad"_s).value, std::numbers::pi);
    }

    void aValueIsKeptExactlyAndShownAsItsShortestText()
    {
        NumberField field(0.0, 1e30, 0.00667, 3);
        QCOMPARE(field.value(), 0.00667);
        QCOMPARE(field.shownText(), u"0.00667"_s);
        QCOMPARE(field.textOf(500.0), u"500.000"_s);
        QCOMPARE(field.textOf(1.18e-9), u"0.00000000118"_s);
        QCOMPARE(field.textOf(1e23), u"100000000000000000000000.000"_s);
        QCOMPARE(field.textOf(-12.5), u"-12.500"_s);
        QCOMPARE(field.textOf(0.0), u"0.000"_s);
    }

    void aTypedNumberOutsideTheRangeIsKeptAndMarked_data()
    {
        QTest::addColumn<bool>("enter");
        QTest::newRow("enter") << true;
        QTest::newRow("focus out") << false;
    }
    void aTypedNumberOutsideTheRangeIsKeptAndMarked()
    {
        QFETCH(bool, enter);
        Form form;
        type(form.angle, u"197.59"_s, enter);
        form.other->setFocus();
        QCOMPARE(form.angle->value(), 197.59);
        QCOMPARE(form.angle->shownText(), u"197.59°"_s);
        QCOMPARE(form.angle->typedProblem(), u"197.59 is outside this field's range (0 to 180)"_s);
        QCOMPARE(sms::fieldErrorText(form.angle), form.angle->typedProblem());
        QCOMPARE(form.angle->property("state").toString(), u"error"_s);
        QCOMPARE(form.angle->toolTip(), form.angle->typedProblem());
        QVERIFY(!form.angle->isOutOfRange()); // not a value from a file

        const int rows = form.layout->rowCount();
        type(form.angle, u"19"_s); // corrected
        QCOMPARE(form.angle->value(), 19.0);
        QCOMPARE(form.angle->typedProblem(), QString());
        QCOMPARE(sms::fieldErrorText(form.angle), QString());
        QCOMPARE(form.angle->toolTip(), QString());
        QCOMPARE(form.layout->rowCount(), rows - 1);
    }

    void aValueFromAFileOutsideTheRangeIsKeptUntilTheUserChangesIt()
    {
        Form form;
        form.angle->setValue(400.0);
        QCOMPARE(form.angle->value(), 400.0);
        QCOMPARE(form.angle->shownText(), u"180.0000°"_s);
        QVERIFY(form.angle->isOutOfRange());
        form.angle->setFocus();
        form.other->setFocus(); // looked at, not changed
        QCOMPARE(form.angle->value(), 400.0);
        form.angle->setRange(0.0, 500.0);
        QCOMPARE(form.angle->shownText(), u"400.0000°"_s);
        QVERIFY(!form.angle->isOutOfRange());
        form.angle->setRange(0.0, 180.0); // a value in range follows the range
        QCOMPARE(form.angle->value(), 180.0);
        form.angle->setValue(400.0);
        form.angle->stepBy(-1);
        QCOMPARE(form.angle->value(), 179.0);
    }

    void anAmbiguousCommaIsNotRead()
    {
        Form form;
        type(form.axis, u"6,928"_s);
        form.other->setFocus();
        QCOMPARE(form.axis->value(), 7000.0);
        QCOMPARE(form.axis->shownText(), u"6,928 km"_s);
        QCOMPARE(form.axis->typedProblem(),
                 u"6,928 can be read as 6928 or 6.928: type it without the comma, or with a point as the decimal sign"_s);
        type(form.axis, u"6928,5"_s);
        QCOMPARE(form.axis->value(), 6928.5);
        QCOMPARE(form.axis->typedProblem(), QString());
    }

    void aTypedUnitIsConvertedAndShownInTheFieldsUnit_data()
    {
        QTest::addColumn<QString>("field");
        QTest::addColumn<QString>("text");
        QTest::addColumn<double>("value");
        QTest::addColumn<QString>("shown");
        const auto row = [](const char* field, const QString& text, double value, const QString& shown) {
            QTest::newRow(qPrintable(QLatin1String(field) + u" "_s + text)) << QString::fromLatin1(field) << text << value << shown;
        };
        row("length", u"12 mm"_s, 0.012, u"0.012 m"_s);
        row("length", u"3 ft"_s, 0.9144, u"0.9144 m"_s);
        row("length", u"25 cm"_s, 0.25, u"0.250 m"_s);
        row("length", u"0.5 m"_s, 0.5, u"0.500 m"_s);
        row("length", u"0.5"_s, 0.5, u"0.500 m"_s);
        row("angle", u"45°"_s, 45.0, u"45.0000°"_s);
        row("angle", u"45 deg"_s, 45.0, u"45.0000°"_s);
        row("temperature", u"300 K"_s, 26.85, u"26.85 °C"_s);
        row("period", u"2 s"_s, 2000.0, u"2000 ms"_s);
        row("period", u"1.5 min"_s, 90000.0, u"90000 ms"_s);
        row("period", u"15"_s, 15.0, u"15 ms"_s);
    }
    void aTypedUnitIsConvertedAndShownInTheFieldsUnit()
    {
        QFETCH(QString, field);
        QFETCH(QString, text);
        QFETCH(double, value);
        QFETCH(QString, shown);
        Form form;
        type(form.of(field), text);
        QCOMPARE(form.of(field)->value(), value);
        QCOMPARE(form.of(field)->shownText(), shown);
        QCOMPARE(form.of(field)->typedProblem(), QString());
    }

    void aUnitThatTheFieldCannotTakeIsKeptAndMarked()
    {
        Form form;
        type(form.length, u"12 kg"_s);
        form.other->setFocus();
        QCOMPARE(form.length->value(), 0.03);
        QCOMPARE(form.length->shownText(), u"12 kg"_s);
        QCOMPARE(form.length->typedProblem(),
                 u"kg is a unit of mass, not of length: type 12 in m, or in mm, cm, km, in or ft"_s);
        form.length->setValue(0.5); // set from the scenario
        QCOMPARE(form.length->shownText(), u"0.500 m"_s);
        QCOMPARE(form.length->typedProblem(), QString());
    }

    void theMarkWaitsWhileAUnitIsStillBeingTyped()
    {
        Form form;
        type(form.length, u"3 f"_s, false);
        QVERIFY(!form.length->typedProblem().isEmpty());
        QCOMPARE(sms::fieldErrorText(form.length), QString());
        QCOMPARE(form.length->value(), 0.03);
        QTest::keyClick(form.length, 't');
        QCOMPARE(form.length->typedProblem(), QString());
        QCOMPARE(form.length->value(), 0.9144);
        type(form.length, u"3 f"_s);
        QCOMPARE(sms::fieldErrorText(form.length), form.length->typedProblem());
        QVERIFY(!form.length->typedProblem().isEmpty());
        type(form.length, u"2 km"_s);
        QCOMPARE(form.length->value(), 2000.0);
        QCOMPARE(form.length->typedProblem(), u"2 km (2000 m) is outside this field's range (0.001 to 1000)"_s);
    }

    void aWholeNumberFieldRefusesAPart()
    {
        Form form;
        type(form.period, u"0.5 ms"_s);
        QCOMPARE(form.period->value(), 0.0);
        QCOMPARE(form.period->typedProblem(),
                 u"0.5 is not a whole number: this field takes whole numbers of ms, or a number with another unit "
                 "(\"1.5 min\")"_s);
        type(form.period, u"0.5 us"_s);
        QCOMPARE(form.period->typedProblem(), u"0.5 us is 0.0005 ms: this field takes whole numbers only"_s);
    }

    void aLetterIsRefusedAndAStepIsExact()
    {
        Form form;
        type(form.length, u"a0.1"_s);
        QCOMPARE(form.length->value(), 0.1);
        form.length->setSingleStep(0.1);
        form.length->stepBy(1);
        form.length->stepBy(1);
        QCOMPARE(form.length->value(), 0.3); // not 0.30000000000000004
        QTest::keyClick(form.length, Qt::Key_Up);
        QCOMPARE(form.length->value(), 0.4);
        form.length->stepBy(100000);
        QCOMPARE(form.length->value(), 1000.0);
    }

    void eachChangeIsToldOnceAlsoWhileTyping()
    {
        Form form;
        const QSignalSpy changed(form.length, &NumberField::valueChanged);
        form.length->setValue(0.03);
        QCOMPARE(changed.size(), 0);
        form.length->setValue(0.04);
        QCOMPARE(changed.size(), 1);
        type(form.length, u"0.25"_s); // 0 is held (below the range), 0., 0.2, 0.25
        QCOMPARE(changed.size(), 4);
        QCOMPARE(changed.back().front().toDouble(), 0.25);
    }

    void theLowestValueCanHaveATextOfItsOwn()
    {
        NumberField field(0.0, 100.0, 0.0, 1, u"s"_s);
        field.setSpecialValueText(u"Every step"_s);
        QCOMPARE(field.shownText(), u"Every step"_s);
        field.show();
        type(&field, u"5"_s);
        QCOMPARE(field.shownText(), u"5.0 s"_s);
        type(&field, u"0"_s);
        QCOMPARE(field.shownText(), u"Every step"_s);
        QCOMPARE(field.value(), 0.0);
    }

    void theWheelScrollsThePageOnly()
    {
        Form form;
        form.length->setFocus();
        QWheelEvent wheel({ 5, 5 }, form.length->mapToGlobal(QPointF(5, 5)), {}, { 0, 120 }, Qt::NoButton,
                          Qt::NoModifier, Qt::NoScrollPhase, false);
        QApplication::sendEvent(form.length, &wheel);
        QCOMPARE(form.length->value(), 0.03);
        QVERIFY(!wheel.isAccepted());
    }

    // The labels in a field ("rw-1" beside its number) start where the fields do: a label column that counts them moves
    // the fields to the right for ever, as in 2.35.0 and 2.36.0.
    void theFieldsStayWhereTheyAreBesideAListWithLabelsOfItsOwn()
    {
        sms::Form form;
        NumberField* first = form.number("first", "A label of some length [m]", { 0, 10 });
        auto* wheels = new sms::NumberList({ .unit = u"rad/s"_s });
        wheels->setNames({ u"rw-1"_s, u"rw-2"_s });
        form.edit("wheels", "Wheels", wheels);
        form.resize(1000, 400);
        form.show();
        QVERIFY(QTest::qWaitForWindowExposed(&form));
        QTest::qWait(50);
        const int x = first->mapTo(&form, QPoint()).x();
        QCOMPARE(wheels->mapTo(&form, QPoint()).x(), x);
        QVERIFY2(x < 400, qPrintable(QString::number(x)));
        for (int turn = 0; turn < 20; ++turn) {
            QTest::qWait(1);
            QCOMPARE(first->mapTo(&form, QPoint()).x(), x);
        }
    }
};

QTEST_MAIN(TestControls)
#include "test_controls.moc"
