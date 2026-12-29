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

/* The messages of NASA cFS as octets (version 1 of the message ID, no extended
 * header): 6 octets as a CCSDS packet, then the time of a telemetry message or
 * the function code and checksum of a command, then the data as they are in
 * the memory of the processor (docs/cfs/CFS_PLAN.md, section 5). C99, so that
 * a program without C++ can use it with the adapter. */
#ifndef SMS_CFS_MESSAGE_H
#define SMS_CFS_MESSAGE_H

#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define SMS_CFS_PRIMARY_HEADER 6u
#define SMS_CFS_COMMAND_HEADER 8u
#define SMS_CFS_TELEMETRY_HEADER 16u
/* What CI_LAB of cFS takes, with the header. It drops a longer message and says nothing. */
#define SMS_CFS_LARGEST 768u

/* A time of cFS: whole seconds from the epoch of its mission, and parts of 2^-16 s. */
typedef struct {
    uint32_t seconds;
    uint16_t subseconds;
} sms_cfs_time;

/* What is wrong with a message. */
typedef enum {
    SMS_CFS_GOOD,
    SMS_CFS_TOO_SHORT,
    SMS_CFS_WRONG_LENGTH,
    SMS_CFS_NOT_A_MESSAGE,
    SMS_CFS_WRONG_CHECKSUM
} sms_cfs_problem;

static inline unsigned sms_cfs_get16(const uint8_t* at) { return (unsigned)at[0] << 8 | at[1]; }

static inline void sms_cfs_put16(uint8_t* at, unsigned value)
{
    at[0] = (uint8_t)(value >> 8);
    at[1] = (uint8_t)value;
}

static inline uint16_t sms_cfs_id(const uint8_t* message) { return (uint16_t)sms_cfs_get16(message); }

static inline int sms_cfs_is_command(const uint8_t* message) { return (message[0] & 0x10u) != 0; }

static inline sms_cfs_time sms_cfs_time_of(const uint8_t* telemetry)
{
    sms_cfs_time time;
    time.seconds = (uint32_t)sms_cfs_get16(telemetry + 6) << 16 | sms_cfs_get16(telemetry + 8);
    time.subseconds = (uint16_t)sms_cfs_get16(telemetry + 10);
    return time;
}

/* The exclusive or of all octets, from 0xFF. It is 0 for a command with its checksum in it. */
static inline uint8_t sms_cfs_checksum(const uint8_t* message, size_t octets)
{
    uint8_t sum = 0xFF;
    size_t i;
    for (i = 0; i < octets; ++i) {
        sum = (uint8_t)(sum ^ message[i]);
    }
    return sum;
}

static inline void sms_cfs_primary_header(uint8_t* message, uint16_t id, uint16_t sequence, size_t octets)
{
    sms_cfs_put16(message, id);
    sms_cfs_put16(message + 2, 0xC000u | (sequence & 0x3FFFu));
    sms_cfs_put16(message + 4, (unsigned)(octets - 7u));
}

/* Writes the header of a telemetry message of `octets` in all; its data go after SMS_CFS_TELEMETRY_HEADER octets. */
static inline void sms_cfs_telemetry_header(uint8_t* message, uint16_t id, uint16_t sequence, sms_cfs_time time, size_t octets)
{
    sms_cfs_primary_header(message, id, sequence, octets);
    sms_cfs_put16(message + 6, time.seconds >> 16);
    sms_cfs_put16(message + 8, time.seconds & 0xFFFFu);
    sms_cfs_put16(message + 10, time.subseconds);
    memset(message + 12, 0, 4);
}

/* Writes the header of a command of `octets` in all. Its arguments must be there already, for the checksum. */
static inline void sms_cfs_command_header(uint8_t* message, uint16_t id, uint16_t sequence, uint8_t function, size_t octets)
{
    sms_cfs_primary_header(message, id, sequence, octets);
    message[6] = function;
    message[7] = 0;
    message[7] = sms_cfs_checksum(message, octets);
}

static inline sms_cfs_problem sms_cfs_check(const uint8_t* message, size_t octets)
{
    if (octets < SMS_CFS_COMMAND_HEADER) {
        return SMS_CFS_TOO_SHORT;
    }
    if (sms_cfs_get16(message + 4) + 7u != octets) {
        return SMS_CFS_WRONG_LENGTH;
    }
    if ((message[0] & 0xE8u) != 0x08u) { /* version 0, with a secondary header */
        return SMS_CFS_NOT_A_MESSAGE;
    }
    if (sms_cfs_is_command(message)) {
        return sms_cfs_checksum(message, octets) == 0 ? SMS_CFS_GOOD : SMS_CFS_WRONG_CHECKSUM;
    }
    return octets < SMS_CFS_TELEMETRY_HEADER ? SMS_CFS_TOO_SHORT : SMS_CFS_GOOD;
}

#endif
