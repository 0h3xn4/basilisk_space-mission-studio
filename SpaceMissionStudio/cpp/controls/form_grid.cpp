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
#include "form_grid.h"

#include "measures.h"

#include <QCheckBox>
#include <QEvent>
#include <QFormLayout>
#include <QLabel>
#include <QSet>
#include <QWidget>

#include <algorithm>

namespace sms {

namespace {

const char* const kWatched = "sms_form_grid"; // on each widget that the grid follows

struct Labels
{
    QList<QWidget*> widened; // labels and check boxes, which take the column's width
    int widest = 0;          // [px] with every other widget in the column
};

int
leftOf(const QFormLayout* form, const QWidget* page)
{
    const QRect area = form->contentsRect();
    return form->parentWidget()->mapTo(page, area.topLeft()).x();
}

Labels
labelsOf(const QFormLayout* form)
{
    Labels labels;
    for (int row = 0; row < form->rowCount(); ++row) {
        QLayoutItem* item = form->itemAt(row, QFormLayout::LabelRole);
        QWidget* widget = item ? item->widget() : nullptr;
        if (!widget || widget->isHidden())
            continue;
        const auto* label = qobject_cast<QLabel*>(widget);
        if (label || qobject_cast<QCheckBox*>(widget))
            labels.widened << widget;
        const int width =
            label
                ? std::min(label->fontMetrics().horizontalAdvance(label->text()) + 2 * label->margin() + 1, kLabelWidth)
                : widget->sizeHint().width();
        labels.widest = std::max(labels.widest, width);
    }
    return labels;
}

/// The widgets in the field column of a form, beside a label: not those that take a whole row, whose own forms share the
/// page's column. The layout that knows a field can lie inside another one, so it is not always that of the parent.
QSet<const QWidget*>
fieldsOf(const QList<QFormLayout*>& forms)
{
    QSet<const QWidget*> fields;
    for (const QFormLayout* form : forms)
        for (int at = 0; at < form->count(); ++at) {
            int row = -1;
            QFormLayout::ItemRole role = QFormLayout::SpanningRole;
            form->getItemPosition(at, &row, &role);
            if (const QWidget* widget = form->itemAt(at)->widget(); widget && role == QFormLayout::FieldRole)
                fields << widget;
        }
    return fields;
}

/// Whether the form is a part of another form's field (a list of numbers beside its label). The page's column must not
/// count its labels: they start where the fields do, so the column would push itself to the right without end.
bool
isInAField(const QFormLayout* form, const QWidget* page, const QSet<const QWidget*>& fields)
{
    for (const QWidget* widget = form->parentWidget(); widget && widget != page; widget = widget->parentWidget())
        if (fields.contains(widget))
            return true;
    return false;
}

} // namespace

FormGrid::FormGrid(QWidget* page)
    : QObject(page)
    , m_page(page)
{
    m_later.setSingleShot(true);
    connect(&m_later, &QTimer::timeout, this, &FormGrid::align);
    page->installEventFilter(this);
    page->setProperty("sms_one_label_column", true); // the grid of a part that is Python's leaves it to this one
}

bool
FormGrid::eventFilter(QObject*, QEvent* event)
{
    if (event->type() == QEvent::Show || event->type() == QEvent::Resize || event->type() == QEvent::LayoutRequest)
        m_later.start(0);
    return false;
}

QList<QFormLayout*>
FormGrid::shownForms() const
{
    const QList<QFormLayout*> all = m_page->findChildren<QFormLayout*>();
    const QSet<const QWidget*> fields = fieldsOf(all);
    QList<QFormLayout*> forms;
    for (QFormLayout* form : all)
        if ((form->parentWidget() == m_page || form->parentWidget()->isVisibleTo(m_page)) &&
            !isInAField(form, m_page, fields))
            forms << form;
    return forms;
}

void
FormGrid::align()
{
    for (const QWidget* above = m_page->parentWidget(); above; above = above->parentWidget())
        if (above->objectName() == m_page->objectName())
            return; // the page that this one is in lines up both
    struct Span
    {
        int left;
        int right;
        QFormLayout* form;
    };
    std::vector<Span> spans;
    for (QFormLayout* form : shownForms()) {
        QWidget* holder = form->parentWidget();
        if (!holder->property(kWatched).toBool()) {
            holder->setProperty(kWatched, true);
            holder->installEventFilter(this);
        }
        const int left = leftOf(form, m_page);
        spans.push_back({ left, left + form->contentsRect().width(), form });
    }
    std::ranges::stable_sort(spans, {}, &Span::left);
    QList<QFormLayout*> column;
    int right = 0;
    for (const Span& span : spans) {
        if (!column.isEmpty() && span.left >= right) {
            alignColumn(column);
            column.clear();
        }
        right = column.isEmpty() ? span.right : std::max(right, span.right);
        column << span.form;
    }
    alignColumn(column);
}

void
FormGrid::alignColumn(const QList<QFormLayout*>& forms)
{
    QList<Labels> labels;
    int fieldsAt = 0;
    for (const QFormLayout* form : forms) {
        labels << labelsOf(form);
        if (!labels.back().widened.isEmpty())
            fieldsAt = std::max(fieldsAt,
                                leftOf(form, m_page) + labels.back().widest + std::max(form->horizontalSpacing(), 0));
    }
    for (qsizetype k = 0; k < forms.size(); ++k) {
        const int width = std::max(fieldsAt - leftOf(forms[k], m_page) - std::max(forms[k]->horizontalSpacing(), 0), 0);
        for (QWidget* widget : labels[k].widened) {
            auto* label = qobject_cast<QLabel*>(widget);
            if (label && !label->wordWrap() && label->fontMetrics().horizontalAdvance(label->text()) > width)
                label->setWordWrap(true);
            if (widget->minimumWidth() != width || widget->maximumWidth() != width)
                widget->setFixedWidth(width);
        }
    }
}

} // namespace sms
