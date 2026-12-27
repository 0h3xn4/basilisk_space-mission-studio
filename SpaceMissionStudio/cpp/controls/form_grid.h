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
// One label column for every form on a page.

#pragma once

#include <QList>
#include <QObject>
#include <QTimer>

class QFormLayout;
class QWidget;

namespace sms {

/// The fields of all forms under a page start at one x, whatever group a form sits in; forms side by side each keep
/// their own column. The column is as wide as the page's longest label needs, and follows what is shown.
class FormGrid : public QObject
{
    Q_OBJECT

  public:
    explicit FormGrid(QWidget* page);

    /// Lines the forms up now (else on the next turn of the event loop after a change).
    void align();

  protected:
    bool eventFilter(QObject* watched, QEvent* event) override;

  private:
    QList<QFormLayout*> shownForms() const;
    void alignColumn(const QList<QFormLayout*>& forms);

    QWidget* m_page;
    QTimer m_later;
};

} // namespace sms
