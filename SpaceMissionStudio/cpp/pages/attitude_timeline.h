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
// The entries of a spacecraft's attitude timeline: each points two body axes at targets.

#pragma once

#include "record_list.h"

class QLabel;

namespace sms {

class ChoiceField;
class NumberField;

/// A target: its kind, and its name or its direction where the kind needs one.
class TargetField : public ValueEditor
{
    Q_OBJECT

  public:
    TargetField(QString role, QStringList stations, QStringList spacecraft, QWidget* parent = nullptr);

    void setValue(const QJsonValue& value) override;
    QJsonValue value(QString* problem) const override;

  private:
    void showParts(const QString& name);

    QStringList m_stations;
    QStringList m_spacecraft;
    bool m_loading = false;
    ChoiceField* m_kind;
    ChoiceField* m_name;
    QWidget* m_direction;
    QList<NumberField*> m_vector;
};

RecordList::Kind attitudeTimeline(const QStringList& stations, const QStringList& spacecraft);
/// The first entry of an empty timeline: nadir, from the start of the run.
QJsonObject firstTimelineEntry();

} // namespace sms
