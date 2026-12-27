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
// A list of names of which each can be ticked.

#pragma once

#include "form.h"
#include "value_editor.h"

class QLabel;
class QListWidget;

namespace sms {

/// Its value is the list of the ticked ones. It stands in the form without a frame, as tall as its rows.
class CheckList : public ListEditor
{
    Q_OBJECT

  public:
    /// `nothing` stands there while nothing is offered. With `unknown` ("%1 (not a third body)") an entry that is not
    /// offered gets a row as well.
    explicit CheckList(const QString& nothing = {}, const QString& unknown = {}, QWidget* parent = nullptr);

    /// What is ticked and still offered stays ticked; edited() stays silent.
    void setChoices(const QList<Choice>& choices);
    void setEntries(const QJsonArray& ticked) override;
    QJsonArray entries(QString* problem) const override;

  protected:
    bool event(QEvent* event) override;

  private:
    void add(const Choice& one, bool ticked);
    void fit();

    QString m_unknown;
    QListWidget* m_list;
    QLabel* m_nothing;
};

} // namespace sms
