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

/// The octets between the run and a flight software program: a connected
/// socket, or two pipes. It does not know what they mean.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>

namespace sms::sil {

using Bytes = std::vector<std::uint8_t>;
/// Calls the wait that it gets; the owner of a lock frees it meanwhile.
using AroundWait = std::function<void(const std::function<void()>&)>;

class Stream {
  public:
    enum class Result { Done, TimedOut, Closed };
    static constexpr double kNoLimit = -1.0;  // [s]

    /// Both take the handles over, and close them. On Windows a pipe is a HANDLE and a socket a SOCKET.
    static std::unique_ptr<Stream> socket(std::intptr_t handle, AroundWait around_wait);
    static std::unique_ptr<Stream> pipes(std::intptr_t from, std::intptr_t to, AroundWait around_wait);

    virtual ~Stream() = default;
    Stream(const Stream&) = delete;
    Stream& operator=(const Stream&) = delete;

    /// Sends all of `data`. The limit counts from the last octets that the
    /// program took or sent. What arrives meanwhile is kept, so a program that
    /// waits to write never holds this up.
    virtual Result send(const Bytes& data, double limit_s) = 0;
    /// Waits until `octets` have arrived and are at data().
    virtual Result wait_for(std::size_t octets, double limit_s) = 0;

    const std::uint8_t* data() const { return arrived_.data() + first_; }
    std::size_t size() const { return arrived_.size() - first_; }
    void drop(std::size_t octets);
    /// Why the last call gave Closed, for a person.
    const std::string& problem() const { return problem_; }

  protected:
    explicit Stream(AroundWait around_wait) : around_wait_(std::move(around_wait)) {}

    void keep(const std::uint8_t* data, std::size_t octets) { arrived_.insert(arrived_.end(), data, data + octets); }
    Result closed(const char* what, const std::string& why = {});

    AroundWait around_wait_;

  private:
    Bytes arrived_;
    std::size_t first_ = 0;  // what is before it is used up
    std::string problem_;
};

}  // namespace sms::sil
