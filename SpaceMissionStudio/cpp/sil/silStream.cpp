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

#include "without_python.hpp"  // first: Python's own rule

#include "silStream.h"

#include "numbers.hpp"
#include "stream.hpp"

#include "architecture/utilities/bskLogging.h"

using namespace sms::sil;

struct SilStream::Parts {
    std::unique_ptr<Stream> stream;
};

SilStream::SilStream() : parts_(std::make_unique<Parts>()) {}
SilStream::~SilStream() = default;

void SilStream::openSocket(std::int64_t handle)
{
    parts_->stream = Stream::socket(static_cast<std::intptr_t>(handle), sms::link::without_python);
}

void SilStream::openPipes(std::int64_t from, std::int64_t to)
{
    parts_->stream = Stream::pipes(static_cast<std::intptr_t>(from), static_cast<std::intptr_t>(to), sms::link::without_python);
}

void SilStream::close() { parts_->stream.reset(); }

int SilStream::send(const std::string& octets, double limitS)
{
    return parts_->stream ? static_cast<int>(parts_->stream->send(octets_of_hex(octets), limitS)) : Closed;
}

int SilStream::waitFor(std::uint32_t octets, double limitS)
{
    return parts_->stream ? static_cast<int>(parts_->stream->wait_for(octets, limitS)) : Closed;
}

std::string SilStream::take(std::uint32_t octets)
{
    if (!parts_->stream || parts_->stream->size() < octets) {
        throw BasiliskError("SIL: so many octets have not arrived");
    }
    std::string found = hex(parts_->stream->data(), octets);
    parts_->stream->drop(octets);
    return found;
}

std::string SilStream::problem() const
{
    return parts_->stream ? parts_->stream->problem() : "the link to the flight software is closed";
}

Stream* SilStream::stream() const { return parts_->stream.get(); }
