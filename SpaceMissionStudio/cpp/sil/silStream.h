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

/// The link to a flight software program or to a firmware program, for Python and for the exchange.
#pragma once

#include <cstdint>
#include <memory>
#include <string>

namespace sms::sil {
class Stream;
}

/// @brief The octets between the run and the program. Python makes the handshake with it, then the exchange has it.
///
/// Each limit is in seconds; one below 0 is none.
class SilStream {
  public:
    /// @brief What a call has done.
    enum Result { Done, TimedOut, Closed };

    SilStream();
    ~SilStream();
    SilStream(const SilStream&) = delete;
    SilStream& operator=(const SilStream&) = delete;

    /// @brief Takes over a connected socket.
    /// @param handle its descriptor, on Windows its SOCKET
    void openSocket(std::int64_t handle);
    /// @brief Takes over two pipes.
    /// @param from the descriptor to read from, on Windows a HANDLE
    /// @param to the one to write to
    void openPipes(std::int64_t from, std::int64_t to);
    /// @brief Ends the link; twice is harmless.
    void close();

    /// @brief Sends octets.
    /// @param octets as hexadecimal digits
    /// @param limitS how long the program may neither take nor send anything [s]
    /// @return the number of a Result
    int send(const std::string& octets, double limitS);
    /// @brief Waits until so many octets are there for take().
    /// @param octets how many
    /// @param limitS how long at most [s]
    /// @return the number of a Result
    int waitFor(std::uint32_t octets, double limitS);
    /// @brief The first octets that have arrived, which are then gone.
    /// @param octets how many; they must be there
    /// @return them, as hexadecimal digits
    std::string take(std::uint32_t octets);
    /// @brief Why the link is closed.
    /// @return a text for a person
    std::string problem() const;

#ifndef SWIG
    /// @brief The link itself, for the exchange.
    /// @return nullptr once it is closed
    sms::sil::Stream* stream() const;
#endif

  private:
    struct Parts;
    std::unique_ptr<Parts> parts_;
};
