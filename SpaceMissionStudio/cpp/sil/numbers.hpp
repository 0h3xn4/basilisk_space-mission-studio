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

/// The numbers in a message: where they are and what type they have.
#pragma once

#include "frames.hpp"

#include <cstdint>
#include <cstring>
#include <string>

namespace sms::sil {

/// NumPy's short name of a number: "f8" is a 64-bit float, "u4" an unsigned integer of 32 bits.
enum class Kind : std::uint8_t { F8, F4, I1, I2, I4, I8, U1, U2, U4, U8, None };

inline Kind kind_of(const std::string& name)
{
    constexpr std::array names{"f8", "f4", "i1", "i2", "i4", "i8", "u1", "u2", "u4", "u8"};
    for (std::size_t i = 0; i < names.size(); ++i) {
        if (name == names[i]) {
            return static_cast<Kind>(i);
        }
    }
    return Kind::None;
}

/// Calls `act` with a number of the type that `kind` says.
template <class Act>
auto with_type(Kind kind, Act act)
{
    switch (kind) {
    case Kind::F4:
        return act(float{});
    case Kind::I1:
        return act(std::int8_t{});
    case Kind::I2:
        return act(std::int16_t{});
    case Kind::I4:
        return act(std::int32_t{});
    case Kind::I8:
        return act(std::int64_t{});
    case Kind::U1:
        return act(std::uint8_t{});
    case Kind::U2:
        return act(std::uint16_t{});
    case Kind::U4:
        return act(std::uint32_t{});
    case Kind::U8:
        return act(std::uint64_t{});
    default:
        return act(double{});
    }
}

inline std::size_t octets_of(Kind kind)
{
    return with_type(kind, [](auto number) { return sizeof number; });
}

inline double read(Kind kind, const std::uint8_t* from)
{
    return with_type(kind, [from](auto number) { return static_cast<double>(get<decltype(number)>(from)); });
}

inline void write(Kind kind, std::uint8_t* to, double value)
{
    with_type(kind, [to, value](auto number) {
        number = static_cast<decltype(number)>(value);
        std::memcpy(to, &number, sizeof number);
        return 0;
    });
}

}  // namespace sms::sil
