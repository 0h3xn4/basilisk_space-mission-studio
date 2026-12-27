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
#include "sheet_style.h"

#include <QCheckBox>
#include <QGroupBox>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QSpinBox>
#include <QStackedWidget>
#include <QTest>
#include <QVBoxLayout>

namespace {

const char* const kSheet = R"(
/* a comment { with: braces } */
QLabel { color: #101010; }
QLabel[tone="link"] { color: #0000ff; }
QLabel#title { color: #00aa00; font-size: 18px; font-weight: 600; }
QFrame#card QLabel { color: #aa0000; }
QStackedWidget > QLabel { color: #123456; }
QLabel[badge] { padding: 1px 8px; }
QPushButton {
    background-color: #ffffff; border: 1px solid #808080; border-radius: 6px; padding: 5px 12px; min-height: 17px;
}
QPushButton:hover { background-color: #eeeeee; }
QPushButton:hover:!pressed { color: #ff0000; }
QPushButton:focus { border: 2px solid #0000ff; padding: 4px 11px; }
QPushButton:disabled { color: #999999; }
QLineEdit { border: 1px solid #808080; padding: 5px 8px; background-color: #ffffff; min-height: 17px; }
QLineEdit:read-only { background-color: #dddddd; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #808080; background-color: #ffffff; }
QCheckBox::indicator:checked { background-color: #0000ff; }
QGroupBox { font-weight: 600; margin-top: 24px; border: none; }
QListWidget { background-color: #ffffff; border: 1px solid #cccccc; outline: none; }
QListWidget::item { padding: 4px 6px; border: none; }
QListWidget::item:selected { background-color: #ccddff; }
)";

} // namespace

class TestStyle : public QObject
{
    Q_OBJECT

  private slots:
    void initTestCase()
    {
        m_style = new sms::SheetStyle;
        QApplication::setStyle(m_style); // which owns it now
        m_style->setSheet(kSheet);
        QCOMPARE(m_style->problems(), QStringList());
    }

    void init() { m_style->setSheet(kSheet); }

    /// What the sheet's language here does not have is named, not dropped silently.
    void whatCannotBeReadIsNamed()
    {
        const sms::Sheet sheet = sms::readSheet("QLabel { color: #1; opacity: 1; margin: 2px } QLabel:nth-child(2) { top: 1px } "
                                                "QTabBar::scroller, QLabel { left: 1em }");
        QCOMPARE(sheet.problems,
                 QStringList({ "color: #1", "opacity: 1", "QLabel:nth-child(2)", "left: 1em", "QTabBar::scroller" }));
    }

    void lengthsSpreadOverTheSidesAsInCss()
    {
        const auto padding = [](const char* text) {
            const sms::Sheet sheet = sms::readSheet(QString("QLabel { padding: %1 }").arg(text));
            sms::Box box;
            sheet.blocks[0][0](box);
            return box.padding;
        };
        QCOMPARE(padding("3px"), QMargins(3, 3, 3, 3));
        QCOMPARE(padding("1px 2px"), QMargins(2, 1, 2, 1));
        QCOMPARE(padding("1px 2px 3px"), QMargins(2, 1, 2, 3));
        QCOMPARE(padding("1px 2px 3px 4px"), QMargins(4, 1, 2, 3));
    }

    /// A name counts more than a property, a property more than a class, and of two equal ones the later wins.
    void theMoreParticularRuleWins()
    {
        QWidget window;
        auto* plain = new QLabel("a", &window);
        auto* link = new QLabel("a", &window);
        link->setProperty("tone", "link");
        auto* title = new QLabel("a", &window);
        title->setObjectName("title");
        title->setProperty("tone", "link");
        window.show();
        const auto colour = [](const QWidget* widget) { return widget->palette().color(QPalette::WindowText).name(); };
        QCOMPARE(colour(plain), "#101010");
        QCOMPARE(colour(link), "#0000ff");
        QCOMPARE(colour(title), "#00aa00");
        QCOMPARE(title->font().pixelSize(), 18);
        QCOMPARE(title->font().weight(), QFont::DemiBold);
    }

    /// `A B` is a B anywhere in an A, `A > B` one straight in it.
    void aRuleCanAskForTheWidgetsAround()
    {
        QWidget window;
        auto* card = new QFrame(&window);
        card->setObjectName("card");
        auto* between = new QWidget(card);
        auto* deep = new QLabel("a", between);
        auto* pages = new QStackedWidget(&window);
        auto* page = new QLabel("a");
        pages->addWidget(page);
        auto* holder = new QWidget;
        auto* inPage = new QLabel("a", holder);
        pages->addWidget(holder);
        window.show();
        deep->ensurePolished();
        page->ensurePolished();
        inPage->ensurePolished();
        QCOMPARE(deep->palette().color(QPalette::WindowText).name(), "#aa0000");
        QCOMPARE(page->palette().color(QPalette::WindowText).name(), "#123456");
        QCOMPARE(inPage->palette().color(QPalette::WindowText).name(), "#101010");
    }

    void eachStateHasItsBox()
    {
        const QPushButton button("Go");
        const sms::Looks looks(sms::readSheet(kSheet));
        const sms::Look* look = const_cast<sms::Looks&>(looks).find(&button);
        QVERIFY(look != nullptr);
        const auto box = [&](quint32 state) -> const sms::Box& { return look->box(sms::Part::Widget, state); };
        QCOMPARE(box(0).background.color().name(), "#ffffff");
        QCOMPARE(box(sms::Hover).background.color().name(), "#eeeeee");
        QCOMPARE(box(sms::Hover).colour->name(), "#ff0000");
        QVERIFY(!box(sms::Hover | sms::Pressed).colour);
        QCOMPARE(box(sms::Focus).border[0].width, 2);
        QCOMPARE(box(sms::Focus).frame(), box(0).frame()); // the ring takes its room from the padding
        // A state that no rule asks for is no box of its own.
        QCOMPARE(&box(sms::Selected | sms::Hover), &box(sms::Hover));
        QVERIFY(look->asks(sms::Hover) && !look->asks(sms::Checked));
    }

    /// The same sizes as Qt's own style-sheet style gives, and close to the same picture.
    void looksAsQtDrawsTheSheet_data()
    {
        QTest::addColumn<int>("which");
        const char* const names[] = { "button", "off", "field", "readOnly", "check", "list", "label" };
        for (int which = 0; which < 7; ++which) {
            QTest::newRow(names[which]) << which;
        }
    }
    void looksAsQtDrawsTheSheet()
    {
        QFETCH(const int, which);
        const auto shown = [which] {
            QWidget* widget = nullptr;
            switch (which) {
                case 0:
                case 1:
                    widget = new QPushButton("Compute");
                    widget->setEnabled(which == 0);
                    break;
                case 2:
                case 3: {
                    auto* field = new QLineEdit("6928.1");
                    field->setReadOnly(which == 3);
                    widget = field;
                    break;
                }
                case 4: {
                    auto* check = new QCheckBox("Drag");
                    check->setChecked(true);
                    widget = check;
                    break;
                }
                case 5: {
                    auto* list = new QListWidget;
                    list->setUniformItemSizes(false);
                    widget = list;
                    break;
                }
                default:
                    widget = new QLabel("Words");
                    widget->setProperty("badge", "normal");
                    break;
            }
            QWidget window; // a page of its own: a window would be drawn by the platform
            auto* layout = new QVBoxLayout(&window);
            layout->addWidget(widget);
            window.resize(220, 140);
            window.show();
            if (auto* list = qobject_cast<QListWidget*>(widget)) { // filled once shown: Qt measures it anew then
                list->addItems({ "one", "two" });
                list->setCurrentRow(1);
            }
            QApplication::processEvents();
            return std::pair(widget->sizeHint(), window.grab().toImage().convertToFormat(QImage::Format_RGB32));
        };
        const auto [size, picture] = shown();
        m_style->setSheet("");
        qApp->setStyleSheet(kSheet);
        const auto [wantedSize, wanted] = shown();
        qApp->setStyleSheet("");
        QCOMPARE(size, wantedSize);
        QCOMPARE(picture.size(), wanted.size());
        int different = 0;
        for (int y = 0; y < wanted.height(); ++y) {
            for (int x = 0; x < wanted.width(); ++x) {
                const QColor a = picture.pixelColor(x, y);
                const QColor b = wanted.pixelColor(x, y);
                const int apart = std::abs(a.red() - b.red()) + std::abs(a.green() - b.green()) + std::abs(a.blue() - b.blue());
                different += apart > 90 ? 1 : 0;
            }
        }
        QVERIFY2(different <= 12, qPrintable(QString("%1 pixels differ").arg(different))); // the round corners' edges
    }

    /// A group box's bold title and its colours are its own: what lies in it keeps its font.
    void aHeadingDoesNotPassItsFontOn()
    {
        QGroupBox group("Title");
        auto* layout = new QVBoxLayout(&group);
        auto* inside = new QSpinBox;
        layout->addWidget(inside);
        group.show();
        QCOMPARE(inside->font().weight(), QFont::Normal);
    }

    /// A new sheet reaches a widget that is shown, and no sheet leaves nothing of the last one behind.
    void aNewSheetReplacesTheLastOne()
    {
        QWidget window;
        auto* label = new QLabel("a", &window);
        label->setObjectName("title");
        auto* button = new QPushButton("b", &window);
        button->setMinimumSize(10, 5);
        const QFont font = label->font();
        const QPalette palette = label->palette();
        window.show();
        QCOMPARE(button->minimumHeight(), 17 + 10 + 2);
        m_style->setSheet("QLabel { color: #ff00ff; }");
        QCOMPARE(label->palette().color(QPalette::WindowText).name(), "#ff00ff");
        QCOMPARE(label->font(), font);
        QCOMPARE(button->minimumSize(), QSize(10, 5));
        m_style->setSheet("");
        QCOMPARE(label->palette(), palette);
    }

    /// Polishing a widget again after a property changed gives it the new look (the app's theme.set_role).
    void polishingAgainReadsTheProperties()
    {
        QLabel label("a");
        label.show();
        label.setProperty("tone", "link");
        QCOMPARE(label.palette().color(QPalette::WindowText).name(), "#101010");
        label.style()->unpolish(&label);
        label.style()->polish(&label);
        QCOMPARE(label.palette().color(QPalette::WindowText).name(), "#0000ff");
    }

    /// What the app gives a widget itself after it was shown is not taken off with the sheet.
    void whatTheAppChangedStays()
    {
        QLabel label("a");
        label.setObjectName("title");
        label.show();
        QFont own = label.font();
        own.setPixelSize(30);
        label.setFont(own);
        m_style->setSheet("");
        QCOMPARE(label.font().pixelSize(), 30);
    }

  private:
    sms::SheetStyle* m_style = nullptr;
};

QTEST_MAIN(TestStyle)
#include "test_style.moc"
