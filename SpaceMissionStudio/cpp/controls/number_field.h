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
// A number and its unit, for every form.

#pragma once

#include <QAbstractSpinBox>
#include <QWheelEvent>

#include <optional>

namespace sms {

/// A field for a number. It never changes a value without a word (gui/widgets.py, HF-03, HF-04, ME-01):
/// - The value is kept exactly and shown as its shortest text, with at least `decimals` decimals.
/// - A value set outside the range (one from a file) is kept until the user changes the field, which shows the
///   nearest allowed value.
/// - A number typed outside the range stays as typed and is marked as an error; it is the value.
/// - "6,928" (6928 or 6.928?) is not read; the value from before stays, and the field says why.
/// - "12 mm" in a field in m is 0.012 m. A unit that the field cannot take is marked and never dropped.
/// The mouse wheel scrolls the page and never changes the value.
class NumberField : public QAbstractSpinBox
{
    Q_OBJECT
    Q_PROPERTY(double value READ value WRITE setValue NOTIFY valueChanged USER true)
    Q_PROPERTY(double minimum READ minimum)
    Q_PROPERTY(double maximum READ maximum)
    Q_PROPERTY(double singleStep READ singleStep WRITE setSingleStep)
    Q_PROPERTY(int decimals READ decimals WRITE setDecimals)
    Q_PROPERTY(bool whole READ isWhole WRITE setWhole)
    Q_PROPERTY(QString prefix READ prefix WRITE setPrefix)
    Q_PROPERTY(QString suffix READ suffix WRITE setSuffix)
    Q_PROPERTY(QString specialValueText READ specialValueText WRITE setSpecialValueText)
    Q_PROPERTY(QString shownText READ shownText)
    Q_PROPERTY(QString typedProblem READ typedProblem)
    Q_PROPERTY(bool outOfRange READ isOutOfRange)

  public:
    explicit NumberField(QWidget* parent = nullptr);
    /// In the order of gui/widgets.py's precise_spin; `unit` as the code spells it ("kg*m^2").
    NumberField(double minimum, double maximum, double value, int decimals, const QString& unit = {});

    /// The font of every number field made from now on: the theme's, with figures of one width.
    static void setNumberFont(const QFont& font);
    static QFont theNumberFont();

    double value() const { return m_held ? m_held->value : m_value; }
    void setValue(double value);
    double minimum() const { return m_minimum; }
    double maximum() const { return m_maximum; }
    /// A value that was in the old range is brought into the new one.
    Q_INVOKABLE void setRange(double minimum, double maximum);
    double singleStep() const { return m_step; }
    void setSingleStep(double step) { m_step = step; }
    int decimals() const { return m_decimals; }
    void setDecimals(int decimals);
    /// Whole numbers only.
    bool isWhole() const { return m_whole; }
    void setWhole(bool whole);
    QString prefix() const { return m_prefix; }
    void setPrefix(const QString& prefix);
    QString suffix() const { return m_suffix; }
    void setSuffix(const QString& suffix);
    void setUnit(const QString& unit);
    /// Shown in place of the lowest value ("Every step").
    QString specialValueText() const { return m_special; }
    void setSpecialValueText(const QString& text);

    /// Why the typed text is not taken as it reads, or "".
    QString typedProblem() const { return m_held ? m_held->problem : QString(); }
    /// Whether the value is outside the range and nobody typed it.
    bool isOutOfRange() const;
    /// What the field shows, with its prefix and unit.
    QString shownText() const;
    /// The shortest text that reads back as exactly `value`, without an exponent.
    QString textOf(double value) const;

    QSize sizeHint() const override;
    QSize minimumSizeHint() const override;
    void stepBy(int steps) override;
    void clear() override;

  signals:
    /// Also while the user types.
    void valueChanged(double value);

  protected:
    StepEnabled stepEnabled() const override;
    QValidator::State validate(QString& text, int& position) const override;
    void fixup(QString&) const override {} // Qt's drops a comma as a thousands separator
    void wheelEvent(QWheelEvent* event) override { event->ignore(); }
    void changeEvent(QEvent* event) override;

  private:
    /// A typed text that is not taken as it reads.
    struct Held
    {
        double value; ///< the typed number outside the range, or the value from before the edit
        QString problem;
        bool marked; ///< not yet while a unit is still being typed
    };
    struct Reading
    {
        std::optional<double> value = {}; ///< in the field's unit
        QString text = {}; ///< the typed text as the message names it
        QString problem = {};
        bool unit = false;        ///< the text has a unit of its own
        bool stillTyping = false; ///< the text may still become a unit that the field takes
        bool partial = false;     ///< not a whole number yet ("-", "1e")
    };

    Reading read(const QString& text) const;
    Reading readWhole(const Reading& typed) const;
    void onEdited(const QString& text);
    void onFinished();
    void hold(double value, const QString& problem, bool mark);
    void drop();
    void showValue();
    void showAffixes();
    double shownValue() const;
    int widthOf(bool withSuffix) const;

    double m_value = 0.0;
    int m_width = 0; ///< [px] what the layout was last told
    double m_minimum = 0.0;
    double m_maximum = 99.99;
    double m_step = 1.0;
    double m_before = 0.0; ///< the value when the edit started
    int m_decimals = 2;
    bool m_whole = false;
    bool m_editing = false;
    QString m_prefix;
    QString m_suffix;
    QString m_special;
    std::optional<Held> m_held;
};

} // namespace sms
