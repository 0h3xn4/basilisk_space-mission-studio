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
// The app's look: Qt's Fusion style, with the boxes, colours and sizes of the application's style sheet drawn here
// (decision CPP-11). Qt has a style that does this for any sheet; it works a widget's rules out again and again, which
// took two thirds of the app's start. This one works them out once for each kind of widget.

#pragma once

#include "look.h"

#include <QIcon>
#include <QPointer>
#include <QProxyStyle>

namespace sms {

class SheetStyle : public QProxyStyle
{
    Q_OBJECT

  public:
    SheetStyle();
    ~SheetStyle() override;

    /// Draws with `sheet` from now on; every widget already shown takes it on. An empty one: plain Fusion.
    void setSheet(const QString& sheet);
    /// What of the sheet could not be read.
    QStringList problems() const;
    /// The icon in place of Qt's `which`, as a message box's.
    void setIcon(StandardPixmap which, const QIcon& icon) { m_icons[which] = icon; }
    /// Called for each combo box ('c'), dialog ('d') and tooltip ('t') that is polished.
    std::function<void(char kind, QWidget*)> onPolished;

    void polish(QWidget* widget) override;
    void unpolish(QWidget* widget) override;
    void polish(QPalette& palette) override { QProxyStyle::polish(palette); }
    void polish(QApplication* app) override { QProxyStyle::polish(app); }
    void unpolish(QApplication* app) override { QProxyStyle::unpolish(app); }

    void drawPrimitive(PrimitiveElement element, const QStyleOption* option, QPainter* painter, const QWidget* widget)
      const override;
    void drawControl(ControlElement element, const QStyleOption* option, QPainter* painter, const QWidget* widget)
      const override;
    void drawComplexControl(ComplexControl control,
                            const QStyleOptionComplex* option,
                            QPainter* painter,
                            const QWidget* widget) const override;
    QRect subElementRect(SubElement element, const QStyleOption* option, const QWidget* widget) const override;
    QRect subControlRect(ComplexControl control,
                         const QStyleOptionComplex* option,
                         SubControl subControl,
                         const QWidget* widget) const override;
    SubControl hitTestComplexControl(ComplexControl control,
                                     const QStyleOptionComplex* option,
                                     const QPoint& position,
                                     const QWidget* widget) const override;
    QSize sizeFromContents(ContentsType type, const QStyleOption* option, const QSize& size, const QWidget* widget)
      const override;
    int pixelMetric(PixelMetric metric, const QStyleOption* option, const QWidget* widget) const override;
    int styleHint(StyleHint hint, const QStyleOption* option, const QWidget* widget, QStyleHintReturn* returned)
      const override;
    QIcon standardIcon(StandardPixmap which, const QStyleOption* option, const QWidget* widget) const override;

  private:
    /// What was put on a widget, to take it off again.
    struct Worn
    {
        const Look* look = nullptr;
        std::optional<QFont> fontBefore, fontGiven;
        std::optional<QPalette> paletteBefore, paletteGiven;
        std::optional<QSize> smallestBefore, smallestGiven, largestBefore, largestGiven;
        bool styledBackground = false;
        bool hover = false;
        QPointer<QWidget> cleared; ///< the widget that no longer fills its own background
        bool polished = false;
    };

    const Look* lookOf(const QWidget* widget) const;
    void wear(QWidget* widget, const Look& look, Worn& worn);
    void takeOff(QWidget* widget);

    void drawImage(const Box& box, QPainter* painter, const QRect& rect) const;
    void drawBox(const Box& box, QPainter* painter, const QRect& rect) const;
    bool drawMenuItem(const Look& look, const QStyleOption* option, QPainter* painter, const QWidget* widget) const;
    void drawToolButton(const Look& look, const QStyleOptionComplex* option, QPainter* painter, const QWidget* widget)
      const;
    void drawSpinBox(const Look& look, const QStyleOptionComplex* option, QPainter* painter) const;
    void drawScrollBar(const Look& look, const QStyleOptionComplex* option, QPainter* painter, const QWidget* widget)
      const;
    void drawGroupBox(const Look& look, const QStyleOptionComplex* option, QPainter* painter, const QWidget* widget)
      const;
    std::optional<QRect> partRect(const Look& look,
                                  ComplexControl control,
                                  const QStyleOptionComplex* option,
                                  SubControl subControl,
                                  const QWidget* widget) const;

    std::unique_ptr<Looks> m_looks;
    QHash<const QObject*, Worn> m_worn;
    QHash<StandardPixmap, QIcon> m_icons;
    mutable QHash<QString, QPixmap> m_images;
};

} // namespace sms
