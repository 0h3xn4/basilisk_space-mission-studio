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
// Which rules of the sheet are about a widget, worked out once for each kind of widget and kept.

#pragma once

#include "sheet.h"

#include <QWidget>

#include <map>
#include <memory>

namespace sms {

/// The rules of one kind of widget (the same classes, name, properties and place), and its boxes in each state.
class Look
{
  public:
    Look(const Sheet& sheet, const std::vector<int>& rules);

    bool has(Part part) const { return m_parts[static_cast<size_t>(part)].rules.size() > 0; }
    const Box& box(Part part, quint32 state = 0) const;
    /// Whether a rule asks for the state in the widget or a part of it.
    bool asks(State state) const { return (m_asked & state) != 0; }

  private:
    struct OnePart
    {
        std::vector<const Rule*> rules;
        quint32 asked = 0; ///< the states its rules ask for: the others change nothing
        mutable std::vector<std::pair<quint32, std::unique_ptr<Box>>> boxes;
    };
    const Sheet& m_sheet;
    std::array<OnePart, static_cast<size_t>(Part::Count)> m_parts;
    quint32 m_asked = 0;
};

/// Every widget's look.
class Looks
{
  public:
    explicit Looks(Sheet sheet);
    Looks(const Looks&) = delete;
    Looks& operator=(const Looks&) = delete;

    const Sheet& sheet() const { return m_sheet; }
    /// The look of `widget` as it is now; null when no rule is about it.
    const Look* find(const QWidget* widget);

  private:
    struct Kind ///< of the same classes
    {
        std::vector<int> rules; ///< those that may be about it
        std::vector<int> attributes;
    };
    const Kind& kindOf(const std::vector<int>& types);
    std::vector<int> typesOf(const QWidget* widget) const;
    bool matches(const Simple& simple, const QWidget* widget, const std::vector<int>& types) const;
    bool matchesPath(const std::vector<Simple>& path, qsizetype last, const QWidget* widget) const;

    Sheet m_sheet;
    std::map<std::vector<int>, Kind> m_kinds;
    std::map<std::vector<int>, std::unique_ptr<Look>> m_looks;
};

} // namespace sms
