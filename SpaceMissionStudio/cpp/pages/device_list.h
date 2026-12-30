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
// A list of a spacecraft's sensors or actuators, and the form of the selected one under it.

#pragma once

#include "value_editor.h"

#include <QHash>
#include <QJsonObject>

class QFrame;
class QLabel;
class QLineEdit;
class QListWidget;
class QPushButton;
class QVBoxLayout;

namespace sms {

class ChoiceField;
class ParamEditor;

/// One device. `kinds` has the kinds of device that there are:
/// {"kind", "label", "hint", "params": rows of a ParamEditor, "template": what a new one has,
///  "catalog": [{"name", "params", ... what its card says}]}
class DeviceForm : public QWidget
{
    Q_OBJECT

  public:
    explicit DeviceForm(QJsonArray kinds, QWidget* parent = nullptr);

    /// `others`: the names that are taken.
    void show(const QJsonObject& device, const QStringList& others);
    /// The device as it is shown; `problem` says what does not read.
    QJsonObject device(QString* problem) const;

  signals:
    void edited();

  private:
    QJsonObject kind() const;
    void showKind(const QJsonObject& params);
    void showCard(int index);
    void showParams(const QJsonObject& params);
    void checkName();

    QJsonArray m_kinds;
    QJsonObject m_device;                  ///< a part that no field shows (its mount) stays as it is
    QHash<QString, QJsonObject> m_edited; ///< the parameters of the kinds that were left, for the way back
    QString m_shown;                       ///< the kind whose parameters are shown
    QStringList m_others;
    bool m_loading = false;
    ChoiceField* m_kind;
    QLineEdit* m_name;
    QLabel* m_hint;
    QWidget* m_catalog;
    ChoiceField* m_product;
    QPushButton* m_apply;
    QFrame* m_card = nullptr;
    QPushButton* m_reset;
    QLabel* m_legend; ///< and m_reset: for a kind that has parameters
    ParamEditor* m_params;
};

class DeviceList : public ListEditor
{
    Q_OBJECT

  public:
    explicit DeviceList(const QJsonArray& kinds, QWidget* parent = nullptr);

    void setEntries(const QJsonArray& entries) override;
    /// A device whose form does not read is in the list as it was; the note over the form says what is wrong.
    QJsonArray entries(QString* problem) const override;

  protected:
    void changeEvent(QEvent* event) override;

  private:
    void add();
    void remove();
    void apply();
    void showRow(int row);
    void showNames();
    void fit();
    QStringList names(qsizetype without = -1) const;

    QJsonArray m_kinds;
    QJsonArray m_devices;
    QListWidget* m_list;
    QFrame* m_problem;
    QLabel* m_why;
    DeviceForm* m_form;
};

} // namespace sms
