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
#include "number_field.h"

#include "field_error.h"
#include "units.h"

#include <QEvent>
#include <QLineEdit>
#include <QPainter>
#include <QRegularExpression>
#include <QStyleOptionSpinBox>

#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kEditMargin = 2; // [px] what a QLineEdit keeps free on each side of its text

/// The editor, with the prefix and the unit drawn beside the text: they are not a part of what the user types.
class AffixEdit : public QLineEdit
{
  public:
    using QLineEdit::QLineEdit;

    void setAffixes(const QString& before, const QString& after)
    {
        if (before == m_before && after == m_after)
            return;
        m_before = before;
        m_after = after;
        fit();
    }
    void fit()
    {
        const QFontMetrics metrics(font());
        setTextMargins(metrics.horizontalAdvance(m_before), 0, metrics.horizontalAdvance(m_after), 0);
        update();
    }

  protected:
    void paintEvent(QPaintEvent* event) override
    {
        QLineEdit::paintEvent(event);
        if (m_before.isEmpty() && m_after.isEmpty())
            return;
        QPainter painter(this);
        painter.setPen(palette().color(QPalette::Text));
        const QRect area = rect().adjusted(kEditMargin, 0, -kEditMargin, 0);
        painter.drawText(area, Qt::AlignLeft | Qt::AlignVCenter, m_before);
        painter.drawText(area, Qt::AlignRight | Qt::AlignVCenter, m_after);
    }
    void changeEvent(QEvent* event) override
    {
        QLineEdit::changeEvent(event);
        if (event->type() == QEvent::FontChange)
            fit();
    }

  private:
    QString m_before;
    QString m_after;
};

QString
general(double value)
{
    return QString::number(value, 'g', 6);
}

bool
isPartial(const QString& text)
{
    static const QStringList partial{ u""_s, u"-"_s, u"+"_s, u"."_s, u"-."_s, u"+."_s };
    return partial.contains(text);
}

// "6,928" is 6928 with a thousands separator and 6.928 with a decimal comma.
bool
isAmbiguous(const QString& number)
{
    static const QRegularExpression pattern(QRegularExpression::anchoredPattern(u"[+-]?[1-9][0-9]{0,2},[0-9]{3}"_s));
    return pattern.match(number).hasMatch();
}

std::optional<double>
parse(QString number)
{
    bool ok = false;
    const double value = number.replace(u',', u'.').toDouble(&ok);
    return ok && std::isfinite(value) ? std::optional(value) : std::nullopt;
}

std::optional<QFont>&
numberFont()
{
    static std::optional<QFont> font;
    return font;
}

} // namespace

void
NumberField::setNumberFont(const QFont& font)
{
    numberFont() = font;
}

QFont
NumberField::theNumberFont()
{
    return numberFont().value_or(QFont());
}

NumberField::NumberField(QWidget* parent)
  : QAbstractSpinBox(parent)
{
    if (numberFont())
        setFont(*numberFont());
    auto* edit = new AffixEdit(this);
    setLineEdit(edit);
    setAlignment(Qt::AlignRight | Qt::AlignVCenter);
    setSizePolicy(QSizePolicy::Minimum, QSizePolicy::Fixed);
    connect(edit, &QLineEdit::textEdited, this, &NumberField::onEdited);
    connect(this, &QAbstractSpinBox::editingFinished, this, &NumberField::onFinished);
    showValue();
}

NumberField::NumberField(double minimum, double maximum, double value, int decimals, const QString& unit)
  : NumberField()
{
    m_minimum = minimum;
    m_maximum = maximum;
    m_decimals = decimals;
    m_value = value;
    m_suffix = units::suffix(unit);
    showValue();
}

QString
NumberField::textOf(double value) const
{
    std::array<char, 64> buffer;
    const auto end = std::to_chars(buffer.data(), buffer.data() + buffer.size(), value, std::chars_format::scientific);
    const QString shortest = QString::fromLatin1(buffer.data(), end.ptr - buffer.data()); // "-1.18e-09"
    const qsizetype at = shortest.indexOf(u'e');
    if (at < 0)
        return shortest;
    QString digits = shortest.left(at).remove(u'.').remove(u'-');
    const int exponent = shortest.mid(at + 1).toInt();
    if (exponent < 0)
        digits.prepend(QString(-exponent, u'0'));
    const qsizetype whole = std::max(exponent, 0) + 1;
    digits = digits.leftJustified(whole, u'0');
    QString fraction = digits.mid(whole);
    while (fraction.endsWith(u'0'))
        fraction.chop(1);
    fraction = fraction.leftJustified(m_whole ? 0 : m_decimals, u'0');
    const QString sign = std::signbit(value) ? u"-"_s : QString();
    return sign + digits.left(whole) + (fraction.isEmpty() ? QString() : u'.' + fraction);
}

double
NumberField::shownValue() const
{
    return std::max(m_minimum, std::min(m_value, m_maximum));
}

bool
NumberField::isOutOfRange() const
{
    return !m_held && (m_value < m_minimum || m_value > m_maximum);
}

void
NumberField::setValue(double value)
{
    if (std::isnan(value))
        return;
    const double before = this->value();
    drop();
    m_value = std::isinf(value) ? std::clamp(value, m_minimum, m_maximum) : value;
    showValue();
    if (m_value != before)
        emit valueChanged(m_value);
}

void
NumberField::setRange(double minimum, double maximum)
{
    const double before = value();
    const bool kept = m_value < m_minimum || m_value > m_maximum;
    m_minimum = minimum;
    m_maximum = std::max(minimum, maximum);
    if (!kept)
        m_value = shownValue();
    if (m_held)
        return;
    showValue();
    updateGeometry();
    if (m_value != before)
        emit valueChanged(m_value);
}

void
NumberField::setDecimals(int decimals)
{
    m_decimals = std::max(decimals, 0);
    if (!m_held)
        showValue();
    updateGeometry();
}

void
NumberField::setWhole(bool whole)
{
    m_whole = whole;
    if (!m_held)
        showValue();
    updateGeometry();
}

void
NumberField::setPrefix(const QString& prefix)
{
    m_prefix = prefix;
    showAffixes();
    updateGeometry();
}

void
NumberField::setSuffix(const QString& suffix)
{
    m_suffix = suffix;
    showAffixes();
    updateGeometry();
}

void
NumberField::setUnit(const QString& unit)
{
    setSuffix(units::suffix(unit));
}

void
NumberField::setSpecialValueText(const QString& text)
{
    m_special = text;
    if (!m_held)
        showValue();
    updateGeometry();
}

void
NumberField::showValue()
{
    const double shown = shownValue();
    lineEdit()->setText(!m_special.isEmpty() && shown == m_minimum ? m_special : textOf(shown));
    showAffixes();
    if (!lineEdit()->hasFocus())
        lineEdit()->home(false); // where there is no room for all digits, the first ones show
    if (const int width = widthOf(true); width != m_width) {
        m_width = width;
        updateGeometry();
    }
}

// The prefix and the unit, except beside the text for the lowest value and a typed text with a unit of its own.
void
NumberField::showAffixes()
{
    const QString text = lineEdit()->text();
    const bool special = !m_special.isEmpty() && text == m_special;
    const auto typed = units::splitTyped(text);
    const bool own = typed && !typed->unit.isEmpty();
    static_cast<AffixEdit*>(lineEdit())->setAffixes(special ? QString() : m_prefix, special || own ? QString() : m_suffix);
}

QString
NumberField::shownText() const
{
    const QString text = lineEdit()->text();
    const auto typed = units::splitTyped(text);
    if (!m_special.isEmpty() && text == m_special)
        return text;
    return m_prefix + text + (typed && !typed->unit.isEmpty() ? QString() : m_suffix);
}

NumberField::Reading
NumberField::read(const QString& typedText) const
{
    const QString text = typedText.trimmed();
    if (!m_special.isEmpty() && text == m_special)
        return { .value = m_minimum, .text = text };
    const auto typed = units::splitTyped(text);
    if (isPartial(text) || (typed && u"eE+-"_s.contains(typed->number.back())))
        return { .partial = true };
    if (!typed)
        return {};
    const QString& number = typed->number;
    const QString fieldUnit = m_suffix.trimmed();
    const QString unit = typed->unit == fieldUnit ? QString() : typed->unit;
    if (isAmbiguous(number)) {
        const QString whole = number.section(u',', 0, 0);
        const QString part = number.section(u',', 1);
        return { .text = unit.isEmpty() ? number : text,
                 .problem = u"%1 can be read as %2%3 or %2.%3: type it without the comma, or with a point as the "
                            "decimal sign"_s.arg(number, whole, part),
                 .unit = !unit.isEmpty() };
    }
    if (unit.isEmpty()) {
        const auto value = parse(number);
        const bool isWholeText = !number.contains(u'.') && !number.contains(u',') && !number.contains(u'e', Qt::CaseInsensitive);
        if (!m_whole || !value || isWholeText)
            return { .value = value, .text = number };
        return { .text = number, // "1.5" may still get a unit ("1.5 min")
                 .problem = u"%1 is not a whole number: this field takes whole numbers"_s.arg(number) +
                            (fieldUnit.isEmpty()
                               ? QString()
                               : u" of %1, or a number with another unit (\"1.5 min\")"_s.arg(fieldUnit)),
                 .stillTyping = true };
    }
    const auto converted = units::convertTyped(number, unit, fieldUnit);
    if (!converted.problem.isEmpty())
        return { .text = text, .problem = converted.problem, .unit = true, .stillTyping = converted.stillTyping };
    return readWhole({ .value = converted.value, .text = text, .unit = true });
}

// A converted value in a field of whole numbers: "1.5 min" is 90 s, "0.5 s" is refused.
NumberField::Reading
NumberField::readWhole(const Reading& typed) const
{
    if (!m_whole)
        return typed;
    const double value = *typed.value;
    if (std::abs(value - std::round(value)) > 1e-9 * std::max(1.0, std::abs(value)))
        return { .text = typed.text,
                 .problem = u"%1 is %2%3: this field takes whole numbers only"_s.arg(
                   typed.text, general(value), m_suffix),
                 .unit = true };
    return { .value = std::round(value), .text = typed.text, .unit = true };
}

QValidator::State
NumberField::validate(QString& text, int&) const
{
    const Reading typed = read(text);
    if (typed.partial || !typed.problem.isEmpty())
        return QValidator::Intermediate; // kept as typed and marked, not refused or cut
    if (!typed.value) {
        const bool special = !m_special.isEmpty() && m_special.startsWith(text);
        return special ? QValidator::Intermediate : QValidator::Invalid;
    }
    return *typed.value >= m_minimum && *typed.value <= m_maximum ? QValidator::Acceptable : QValidator::Intermediate;
}

void
NumberField::onEdited(const QString& text)
{
    if (!m_editing) {
        m_editing = true;
        m_before = value();
    }
    showAffixes();
    const Reading typed = read(text);
    if (typed.partial)
        return;
    if (!typed.problem.isEmpty()) {
        hold(m_before, typed.problem, !typed.stillTyping);
        return;
    }
    if (!typed.value)
        return;
    const double read = *typed.value;
    if (read < m_minimum || read > m_maximum) {
        const QString shown =
          typed.unit ? u"%1 (%2%3)"_s.arg(typed.text, general(read), m_suffix) : typed.text;
        hold(read,
             u"%1 is outside this field's range (%2 to %3)"_s.arg(shown, general(m_minimum), general(m_maximum)),
             true);
        return;
    }
    const double before = value();
    drop();
    m_value = read;
    if (m_value != before)
        emit valueChanged(m_value);
}

void
NumberField::hold(double value, const QString& problem, bool mark)
{
    const double before = this->value();
    m_held = Held{ value, problem, mark };
    if (mark)
        showFieldError(this, problem);
    else
        clearFieldError(this);
    if (value != before)
        emit valueChanged(value);
}

void
NumberField::drop()
{
    if (!m_held)
        return;
    m_held.reset();
    clearFieldError(this);
}

void
NumberField::onFinished()
{
    m_editing = false;
    if (!m_held) {
        showValue(); // "12 mm" in the field's unit again
    } else if (!m_held->marked) {
        m_held->marked = true; // "3 f" left as it is: now it is an error
        showFieldError(this, m_held->problem);
    }
}

void
NumberField::stepBy(int steps)
{
    const double from = std::clamp(value(), m_minimum, m_maximum);
    double to = from + steps * m_step;
    // The sum has a tail of binary digits (0.1 + 0.2): the nearest number with the decimals of the two instead.
    const auto places = [this](double number) {
        const QString text = textOf(number);
        return text.contains(u'.') ? int(text.size() - text.indexOf(u'.') - 1) : 0;
    };
    to = QString::number(to, 'f', std::max(places(from), places(m_step))).toDouble();
    m_editing = false;
    setValue(std::clamp(to, m_minimum, m_maximum));
    selectAll();
}

QAbstractSpinBox::StepEnabled
NumberField::stepEnabled() const
{
    if (isReadOnly())
        return StepNone;
    StepEnabled enabled = StepNone;
    if (value() < m_maximum)
        enabled |= StepUpEnabled;
    if (value() > m_minimum)
        enabled |= StepDownEnabled;
    return enabled;
}

void
NumberField::clear()
{
    lineEdit()->clear();
}

void
NumberField::changeEvent(QEvent* event)
{
    QAbstractSpinBox::changeEvent(event);
    if (event->type() == QEvent::FontChange)
        updateGeometry();
}

// As Qt's own number fields: room for the lowest and the highest value, at most 18 characters of each; and for the value.
int
NumberField::widthOf(bool withSuffix) const
{
    const QFontMetrics metrics(fontMetrics());
    const QString fixed = m_prefix + (withSuffix ? m_suffix : QString()) + u' ';
    int width = 0;
    for (const double value : { m_minimum, m_maximum })
        width = std::max(width, metrics.horizontalAdvance(textOf(value).left(18) + fixed));
    width = std::max(width, metrics.horizontalAdvance(textOf(shownValue()) + fixed));
    if (!m_special.isEmpty())
        width = std::max(width, metrics.horizontalAdvance(m_special));
    return width + 2; // the cursor
}

QSize
NumberField::sizeHint() const
{
    ensurePolished();
    QStyleOptionSpinBox option;
    initStyleOption(&option);
    const QSize content(widthOf(true), lineEdit()->sizeHint().height());
    return style()->sizeFromContents(QStyle::CT_SpinBox, &option, content, this);
}

QSize
NumberField::minimumSizeHint() const
{
    ensurePolished();
    QStyleOptionSpinBox option;
    initStyleOption(&option);
    const QSize content(widthOf(false), lineEdit()->minimumSizeHint().height());
    return style()->sizeFromContents(QStyle::CT_SpinBox, &option, content, this);
}

} // namespace sms
