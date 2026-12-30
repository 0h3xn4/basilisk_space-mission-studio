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
// The parameters of the pointing mode, and the control gains that follow from a bandwidth and a damping ratio.

#pragma once

#include "value_editor.h"

#include <QHash>
#include <QJsonObject>

class QLabel;
class QPushButton;

namespace sms {

class ChoiceField;
class Form;
class ParamEditor;

/// The parameters of the pointing mode. `modes` has what the app knows of each: {"hillPoint": {"params": rows of a
/// ParamEditor, "template": what a new one has}}
class ModeParams : public ValueEditor
{
    Q_OBJECT

  public:
    ModeParams(QJsonObject modes, ChoiceField* mode, QWidget* parent = nullptr);

    /// The user chose another mode: shows its parameters as they were when it was left, or its template.
    void changeMode();

    /// The parameters of the mode that `mode` shows.
    void setValue(const QJsonValue& params) override;
    QJsonValue value(QString* problem) const override;

  private:
    void show(const QJsonObject& params);

    QJsonObject m_modes;
    ChoiceField* m_mode;
    QString m_shown; ///< the mode whose parameters are shown
    QHash<QString, QJsonObject> m_left; ///< the parameters as they were when a mode was left
    QLabel* m_legend;                   ///< and m_reset: for a mode that has parameters
    QPushButton* m_reset;
    ParamEditor* m_params;
};

/// The groups "Gains from bandwidth and damping" and "Control gains". The gains that a design gives, the ones that
/// stand in for missing ones and what the gains give are worked out by the app, which tells them (page_values.py).
/// `offers`: {"params": rows of a ParamEditor, "tip": where the gains without a tick come from}
void controlGains(Form& form, const QJsonObject& offers);

} // namespace sms
