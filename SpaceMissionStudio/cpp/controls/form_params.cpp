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
// The rows of parameters that are known only while the app runs (gui/param_form.py).

#include "form.h"

#include "choice_field.h"
#include "marks.h"
#include "measures.h"
#include "units.h"

#include <QFormLayout>
#include <QGridLayout>
#include <QJsonArray>
#include <QLabel>
#include <QPushButton>
#include <QStyle>

#include <cmath>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kParamWidth = 200;     // [px] a number, or the least of a text
constexpr int kTextWidth = 220;      // [px]
constexpr int kComponentWidth = 130; // [px]

/// Numbers and their unit on one line, and a button after them where the line has room, else under them.
class VectorRow : public QWidget
{
  public:
    VectorRow()
    {
        setObjectName("vectorRow");
        setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Preferred); // its width then says what room there is
        m_grid = new QGridLayout(this);
        m_grid->setContentsMargins(0, 0, 0, 0);
        m_grid->setSizeConstraint(QLayout::SetNoConstraint); // it can be narrower than one line
    }

    void
    add(QWidget* widget)
    {
        m_grid->addWidget(widget, 0, static_cast<int>(m_items.size()));
        m_items << widget;
        for (int column = 0; column <= m_items.size() + 1; ++column)
            m_grid->setColumnStretch(column, column == m_items.size() + 1 ? 1 : 0); // the line keeps to the left
    }

    void
    setExtra(QWidget* widget)
    {
        m_extra = widget;
        place();
    }

    QSize
    sizeHint() const override
    {
        return { lineWidth(true), QWidget::sizeHint().height() };
    }
    QSize
    minimumSizeHint() const override
    {
        return { lineWidth(false), m_grid->minimumSize().height() };
    }

  protected:
    void
    resizeEvent(QResizeEvent* event) override
    {
        QWidget::resizeEvent(event);
        const bool wide = width() >= lineWidth(true);
        if (m_extra && wide != m_wide) {
            m_wide = wide;
            place();
            updateGeometry(); // one line more or less
        }
    }

  private:
    void
    place()
    {
        const int count = static_cast<int>(m_items.size());
        m_grid->removeWidget(m_extra);
        if (m_wide)
            m_grid->addWidget(m_extra, 0, count);
        else
            m_grid->addWidget(m_extra, 1, 0, 1, count, Qt::AlignLeft);
    }

    int
    lineWidth(bool withExtra) const
    {
        QList<QWidget*> widgets = m_items;
        if (withExtra && m_extra)
            widgets << m_extra;
        const int gap = m_grid->horizontalSpacing();
        const QMargins margins = contentsMargins();
        int width = margins.left() + margins.right() +
                    static_cast<int>(widgets.size() - 1) *
                        (gap >= 0 ? gap : style()->pixelMetric(QStyle::PM_LayoutHorizontalSpacing));
        for (const QWidget* widget : widgets)
            width += widget->sizeHint().expandedTo(widget->minimumSize()).boundedTo(widget->maximumSize()).width();
        return width;
    }

    QGridLayout* m_grid;
    QList<QWidget*> m_items;
    QWidget* m_extra = nullptr;
    bool m_wide = true;
};

NumberField*
paramNumber(const Param& of, double range, int decimals, double initial)
{
    auto* field = new NumberField(-range, range, initial, decimals);
    field->setWhole(of.whole);
    field->setProperty(kTold, true);
    return field;
}

} // namespace

void
Form::heading(const QString& text)
{
    auto* label = quiet(new QLabel(text));
    label->setProperty("role", "heading");
    rows()->addRow(label);
}

void
Form::param(const Param& of)
{
    QWidget* field = nullptr;
    std::function<void(const QJsonValue&)> show;
    std::function<QJsonValue()> read;
    const std::function<void()> tell = [this, key = of.key] {
        const auto bound = std::ranges::find(m_bound, key, &Bound::path);
        change(key, bound->read());
    };
    switch (of.kind) {
        case Param::Kind::Yes: {
            auto* box = new QCheckBox(u"Yes"_s);
            box->setProperty(kTold, true);
            show = [box](const QJsonValue& value) { box->setChecked(value.toBool()); };
            read = [box] { return QJsonValue(box->isChecked()); };
            connect(box, &QCheckBox::toggled, this, tell);
            field = box;
            break;
        }
        case Param::Kind::Text: {
            auto* box = new ChoiceField;
            box->setProperty(kTold, true);
            box->setEditable(of.editable);
            box->addItems(of.choices);
            box->setMinimumWidth(kTextWidth);
            show = [box](const QJsonValue& value) {
                const QString text = value.toString();
                if (text.isEmpty())
                    return;
                if (box->findText(text) < 0)
                    box->addItem(text);
                box->setCurrentText(text);
            };
            read = [box] { return QJsonValue(box->currentText().trimmed()); };
            connect(box, &QComboBox::currentTextChanged, this, tell);
            field = box;
            break;
        }
        case Param::Kind::Vector: {
            auto* row = new VectorRow;
            QList<NumberField*> boxes;
            for (int k = 0; k < 3; ++k) {
                NumberField* box = paramNumber(of, 1.0e6, 6, of.example[k].toDouble() * of.scale);
                box->setSingleStep(0.1);
                box->setPrefix(u"%1  "_s.arg(QChar(u'x' + k)));
                box->setMinimumWidth(kComponentWidth);
                box->setMaximumWidth(kVectorWidth);
                box->setProperty(kPath, u"%1[%2]"_s.arg(of.key).arg(k));
                m_fields.insert(u"%1[%2]"_s.arg(of.key).arg(k), box);
                connect(box, &NumberField::valueChanged, this, tell);
                row->add(box);
                boxes << box;
            }
            if (!of.unit.isEmpty())
                row->add(new QLabel(units::display(of.unit).value_or(of.unit)));
            if (of.normalizable) {
                auto* normalize = new QPushButton(u"Normalize"_s);
                normalize->setAutoDefault(false);
                normalize->setToolTip(u"Rescale to a unit vector (keeps the direction)."_s);
                connect(normalize, &QPushButton::clicked, this, [boxes] {
                    const double size =
                        std::sqrt(boxes[0]->value() * boxes[0]->value() + boxes[1]->value() * boxes[1]->value() +
                                  boxes[2]->value() * boxes[2]->value());
                    if (size > 0.0)
                        for (NumberField* box : boxes)
                            box->setValue(box->value() / size);
                });
                row->setExtra(normalize);
            }
            show = [boxes, scale = of.scale](const QJsonValue& value) {
                for (int k = 0; k < 3; ++k)
                    boxes[k]->setValue(value[k].toDouble() * scale);
            };
            read = [boxes, scale = of.scale] {
                QJsonArray values;
                for (const NumberField* box : boxes)
                    values << box->value() / scale;
                return QJsonValue(values);
            };
            field = row;
            break;
        }
        case Param::Kind::Number: {
            NumberField* box = paramNumber(of, 1.0e12, of.whole ? 0 : 3, of.example.toDouble() * of.scale);
            box->setUnit(of.unit);
            box->setFixedWidth(kParamWidth);
            show = [box, scale = of.scale](const QJsonValue& value) { box->setValue(value.toDouble() * scale); };
            read = [box, scale = of.scale] { return QJsonValue(box->value() / scale); };
            connect(box, &NumberField::valueChanged, this, tell);
            field = box;
            break;
        }
    }
    field->setToolTip(of.tip);
    field->setProperty(kPath, of.key);

    QWidget* label = nullptr;
    QCheckBox* include = nullptr;
    if (of.required) {
        label = new QLabel(of.text);
        label->setToolTip(of.tip);
    } else {
        label = include = newTick(of.key, of.text, of.tip + u"\n\nUnticked: the default is used."_s);
        field->setEnabled(false);
        connect(include, &QCheckBox::toggled, field, &QWidget::setEnabled);
        connect(include, &QCheckBox::toggled, this, tell);
    }
    bind(
        of.key,
        field,
        [include, show, example = of.example, fresh = true](const QJsonValue& value) mutable {
            if (include)
                include->setChecked(!value.isUndefined());
            if (!value.isUndefined())
                show(value);
            else if (!include || fresh) // once the tick is taken off, what was typed stays there for the next one
                show(example);
            fresh = false;
        },
        [include, read] { return include && !include->isChecked() ? QJsonValue(QJsonValue::Undefined) : read(); });
    if (of.kind != Param::Kind::Vector) {
        rows()->addRow(label, field);
        return;
    }
    rows()->addRow(label);
    if (include) // under the label's text: past the check box and its gap
        field->setContentsMargins(include->style()->pixelMetric(QStyle::PM_IndicatorWidth, nullptr, include) +
                                      include->style()->pixelMetric(QStyle::PM_CheckBoxLabelSpacing, nullptr, include),
                                  0,
                                  0,
                                  0);
    rows()->addRow(field);
}

} // namespace sms
