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
// What edits one value of the record that is more than a number or a text: a list, a target.

#pragma once

#include <QJsonArray>
#include <QJsonValue>
#include <QWidget>

namespace sms {

class ValueEditor : public QWidget
{
    Q_OBJECT

  public:
    using QWidget::QWidget;

    /// edited() stays silent.
    virtual void setValue(const QJsonValue& value) = 0;
    /// The value as it is shown; `problem` says what does not read, and is empty without one.
    virtual QJsonValue value(QString* problem) const = 0;

  signals:
    /// The user changed the value, or something in it that does not read.
    void edited();
};

/// A table, a list of numbers, a list of devices ...
class ListEditor : public ValueEditor
{
  public:
    using ValueEditor::ValueEditor;

    virtual void setEntries(const QJsonArray& entries) = 0;
    virtual QJsonArray entries(QString* problem) const = 0;

    void
    setValue(const QJsonValue& value) final
    {
        setEntries(value.toArray());
    }
    QJsonValue
    value(QString* problem) const final
    {
        return entries(problem);
    }
};

} // namespace sms
