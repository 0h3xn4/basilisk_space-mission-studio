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

/* The commands that a program on the Software Bus of cFS can give to the
 * flight software of a scenario, and the messages that answer them
 * (docs/cfs/CFS_PLAN.md, section 7). One file of C99 for all scenarios: what
 * a scenario has is in the table. It knows no Basilisk, no socket and no cFS.
 *
 * The caller gives each message with the command ID to sms_adapter_take(),
 * does what the command says, and sends the messages that the adapter makes. */
#ifndef SMS_ADAPTER_H
#define SMS_ADAPTER_H

#include "cfs_message.h"

#ifdef __cplusplus
extern "C" {
#endif

#define SMS_ADAPTER_VERSION 1

/* The function codes. 0 and 1 are the same in the apps of cFS. */
typedef enum {
    SMS_NOOP = 0,
    SMS_RESET_COUNTERS = 1,
    SMS_RESET = 2,               /* the reset function of each module of the flight software */
    SMS_ENABLE = 3,              /* its outputs reach the actuators, as at the start */
    SMS_DISABLE = 4,             /* the actuators get 0 */
    SMS_SET_PARAMETER = 5,       /* uint32 number, uint32 0, double value */
    SMS_DUMP_PARAMETERS = 6,     /* one message with each value */
    SMS_SET_MODE = 7,            /* uint16 mode, uint16 the mode that must be in force, or SMS_ANY */
    SMS_SET_WHEEL_AVAILABLE = 8, /* uint16 wheel, uint16 0 or 1 */
    SMS_SET_DEVICE_POWER = 9,    /* uint16 device, uint16 0 or 1 */
    SMS_FIRST_PROGRAM_COMMAND = 32 /* and up: the commands of the user's own program, each argument a double */
} sms_function;

#define SMS_ANY 0xFFFFu

/* Why a command did not act. */
typedef enum {
    SMS_ACCEPTED,
    SMS_NOT_A_COMMAND, /* its header is wrong */
    SMS_WRONG_CHECKSUM,
    SMS_UNKNOWN_CODE,
    SMS_WRONG_LENGTH,
    SMS_NOT_IN_THIS_RUN, /* the scenario has no such part */
    SMS_OUT_OF_RANGE,
    SMS_OTHER_MODE, /* the mode in force is not the one that the command starts from */
    SMS_PROGRAM_REFUSED, /* the user's own program does not take it */
    SMS_RESULTS
} sms_result;

/* What a scenario has. */
typedef struct {
    uint16_t command_id, housekeeping_id, monitor_id, event_id, parameter_id;
    uint8_t can_disable;
    uint16_t modes, wheels, devices;
    uint32_t parameters;
    const uint8_t* program_arguments; /* of each command from SMS_FIRST_PROGRAM_COMMAND on */
    uint16_t program_commands;
} sms_adapter_table;

typedef struct {
    sms_adapter_table table;
    uint32_t accepted, refused;
    uint16_t mode; /* in force; the caller keeps it up to date */
    uint8_t enabled, last_code, last_result;
    uint16_t housekeeping_count, monitor_count, event_count, parameter_count;
    uint32_t events;
} sms_adapter;

/* A command that the caller must do now. */
typedef struct {
    uint8_t code;
    uint32_t number; /* of the parameter, mode, wheel or device */
    double value;    /* of the parameter; 0 or 1 for a wheel and a device */
    const uint8_t* arguments; /* of a program's command, in the message */
} sms_command;

/* SMS_HK, SMS_MONITOR, SMS_EVENT and SMS_PARAMETER after their header of 16 octets. */
typedef struct {
    uint32_t accepted, refused, heartbeat;
    uint16_t mode;
    uint8_t enabled, last_code, last_result, version;
    uint16_t spare;
} sms_housekeeping;

enum { SMS_SIGNALS = 7, SMS_EVENT_TEXT = 104 };
/* What the mode changes of a scenario look at, for the app LC of cFS, which compares numbers of 32 bits. */
typedef struct {
    float signals[SMS_SIGNALS]; /* in the order of schema/flight_software.py MODE_SIGNALS; no number: not in this run */
    uint32_t mode;
} sms_monitor;

typedef enum { SMS_DEBUG = 1, SMS_INFORMATION = 2, SMS_ERROR = 3 } sms_event_kind; /* as the event types of cFE */
typedef struct {
    uint32_t number;
    uint32_t kind;
    char text[SMS_EVENT_TEXT]; /* ends with a 0 */
} sms_event;

typedef struct {
    uint32_t number, of;
    double value;
} sms_parameter;

/* The most octets of a message that the functions below write. */
#define SMS_ADAPTER_LARGEST (SMS_CFS_TELEMETRY_HEADER + sizeof(sms_event))

void sms_adapter_start(sms_adapter* adapter, const sms_adapter_table* table);

/* Checks the message and counts it. SMS_ACCEPTED: do `command`. */
sms_result sms_adapter_take(sms_adapter* adapter, const uint8_t* message, size_t octets, sms_command* command);

/* A command that the caller could not do after all. */
void sms_adapter_refuse(sms_adapter* adapter, uint8_t code, sms_result why);

const char* sms_function_name(unsigned code);
const char* sms_result_text(sms_result result);

/* Each writes one message to `out` and returns its octets. */
size_t sms_adapter_housekeeping(sms_adapter* adapter, uint32_t heartbeat, sms_cfs_time time, uint8_t* out);
size_t sms_adapter_monitor(sms_adapter* adapter, const sms_monitor* monitor, sms_cfs_time time, uint8_t* out);
size_t sms_adapter_event(sms_adapter* adapter, sms_event_kind kind, const char* text, sms_cfs_time time, uint8_t* out);
size_t sms_adapter_parameter(sms_adapter* adapter, uint32_t number, double value, sms_cfs_time time, uint8_t* out);

#ifdef __cplusplus
}
#endif

#endif
