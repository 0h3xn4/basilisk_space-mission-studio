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
// A drop-down list of a form.

#pragma once

#include <QComboBox>
#include <QWheelEvent>

namespace sms {

/// The mouse wheel scrolls the page and never changes the choice. An entry longer than the field ends in "…"; the
/// open list shows it whole. Each entry's data is its value in the record.
class ChoiceField : public QComboBox
{
    Q_OBJECT

  public:
    explicit ChoiceField(QWidget* parent = nullptr);

    QSize sizeHint() const override;

  protected:
    void paintEvent(QPaintEvent* event) override;
    void wheelEvent(QWheelEvent* event) override { event->ignore(); }
};

} // namespace sms
