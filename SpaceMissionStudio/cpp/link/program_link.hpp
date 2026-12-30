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

/// The commands of a ground tool or of cFS that are for a flight software
/// program, and the events of that program. No Basilisk and no socket here.
#pragma once

#include <string>
#include <vector>

/// @brief Where the exchange with a program gets its commands and tells what the program said.
class ProgramLink {
  public:
    virtual ~ProgramLink() = default;

    /// @brief The next command of this step; its answer goes to answerProgram().
    /// @param name its name
    /// @param numbers its arguments
    /// @return whether there is one
    virtual bool nextForProgram(std::string& name, std::vector<double>& numbers) = 0;
    /// @brief What the program said to the command of nextForProgram().
    /// @param accepted whether it takes the command
    virtual void answerProgram(bool accepted) = 0;
    /// @brief Something that the program reported.
    /// @param severity from 0, debug, to 3, error
    /// @param text what it said, in UTF-8
    virtual void programEvent(int severity, const std::string& text) = 0;
};
