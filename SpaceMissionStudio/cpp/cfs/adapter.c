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

#include "adapter.h"

#include <float.h>
#include <math.h>

void sms_adapter_start(sms_adapter* adapter, const sms_adapter_table* table)
{
    memset(adapter, 0, sizeof *adapter);
    adapter->table = *table;
    adapter->enabled = 1;
}

/* The octets of the arguments of a command; -1 for a code that is none. */
static int arguments_of(const sms_adapter_table* table, unsigned code)
{
    switch (code) {
    case SMS_NOOP:
    case SMS_RESET_COUNTERS:
    case SMS_RESET:
    case SMS_ENABLE:
    case SMS_DISABLE:
    case SMS_DUMP_PARAMETERS:
        return 0;
    case SMS_SET_PARAMETER:
        return 16;
    case SMS_SET_MODE:
    case SMS_SET_WHEEL_AVAILABLE:
    case SMS_SET_DEVICE_POWER:
        return 4;
    default:
        if (code >= SMS_FIRST_PROGRAM_COMMAND && code - SMS_FIRST_PROGRAM_COMMAND < table->program_commands) {
            return 8 * table->program_arguments[code - SMS_FIRST_PROGRAM_COMMAND];
        }
        return -1;
    }
}

/* A choice of 0 or 1 for one of `count` parts. */
static sms_result check_switch(const sms_command* command, uint32_t count)
{
    if (count == 0) {
        return SMS_NOT_IN_THIS_RUN;
    }
    return command->number < count && command->value <= 1.0 ? SMS_ACCEPTED : SMS_OUT_OF_RANGE;
}

static sms_result check(const sms_adapter* adapter, const uint8_t* message, size_t octets, sms_command* command)
{
    const sms_adapter_table* table = &adapter->table;
    const uint8_t* arguments = message + SMS_CFS_COMMAND_HEADER;
    uint16_t pair[2] = {0, 0};
    int expected;
    const sms_cfs_problem problem = sms_cfs_check(message, octets);

    if ((problem != SMS_CFS_GOOD && problem != SMS_CFS_WRONG_CHECKSUM) || !sms_cfs_is_command(message)) {
        return SMS_NOT_A_COMMAND;
    }
    command->code = message[6];
    if (problem == SMS_CFS_WRONG_CHECKSUM) {
        return SMS_WRONG_CHECKSUM;
    }
    expected = arguments_of(table, command->code);
    if (expected < 0) {
        return SMS_UNKNOWN_CODE;
    }
    if (octets != SMS_CFS_COMMAND_HEADER + (size_t)expected) {
        return SMS_WRONG_LENGTH;
    }
    if (expected == 4) {
        memcpy(pair, arguments, sizeof pair);
        command->number = pair[0];
        command->value = pair[1];
    }
    switch (command->code) {
    case SMS_ENABLE:
    case SMS_DISABLE:
        return table->can_disable ? SMS_ACCEPTED : SMS_NOT_IN_THIS_RUN;
    case SMS_DUMP_PARAMETERS:
        return table->parameters > 0 ? SMS_ACCEPTED : SMS_NOT_IN_THIS_RUN;
    case SMS_SET_PARAMETER:
        memcpy(&command->number, arguments, sizeof command->number);
        memcpy(&command->value, arguments + 8, sizeof command->value);
        if (table->parameters == 0) {
            return SMS_NOT_IN_THIS_RUN;
        }
        return command->number < table->parameters && fabs(command->value) <= DBL_MAX ? SMS_ACCEPTED : SMS_OUT_OF_RANGE;
    case SMS_SET_MODE:
        if (table->modes == 0) {
            return SMS_NOT_IN_THIS_RUN;
        }
        if (command->number >= table->modes || (pair[1] != SMS_ANY && pair[1] >= table->modes)) {
            return SMS_OUT_OF_RANGE;
        }
        return pair[1] == SMS_ANY || pair[1] == adapter->mode ? SMS_ACCEPTED : SMS_OTHER_MODE;
    case SMS_SET_WHEEL_AVAILABLE:
        return check_switch(command, table->wheels);
    case SMS_SET_DEVICE_POWER:
        return check_switch(command, table->devices);
    default:
        command->arguments = command->code >= SMS_FIRST_PROGRAM_COMMAND ? arguments : NULL;
        return SMS_ACCEPTED;
    }
}

sms_result sms_adapter_take(sms_adapter* adapter, const uint8_t* message, size_t octets, sms_command* command)
{
    sms_result result;
    memset(command, 0, sizeof *command);
    result = check(adapter, message, octets, command);
    adapter->last_code = command->code;
    adapter->last_result = (uint8_t)result;
    if (result != SMS_ACCEPTED) {
        ++adapter->refused;
        return result;
    }
    ++adapter->accepted;
    if (command->code == SMS_RESET_COUNTERS) {
        adapter->accepted = 0;
        adapter->refused = 0;
    } else if (command->code == SMS_ENABLE || command->code == SMS_DISABLE) {
        adapter->enabled = command->code == SMS_ENABLE;
    }
    return result;
}

void sms_adapter_refuse(sms_adapter* adapter, uint8_t code, sms_result why)
{
    if (adapter->accepted > 0) { /* a RESET_COUNTERS can have come after it */
        --adapter->accepted;
    }
    ++adapter->refused;
    adapter->last_code = code;
    adapter->last_result = (uint8_t)why;
}

const char* sms_function_name(unsigned code)
{
    static const char* const names[] = {"NOOP",          "RESET_COUNTERS",  "RESET",    "ENABLE",
                                        "DISABLE",       "SET_PARAMETER",   "DUMP_PARAMETERS", "SET_MODE",
                                        "SET_WHEEL_AVAILABLE", "SET_DEVICE_POWER"};
    if (code < sizeof names / sizeof names[0]) {
        return names[code];
    }
    return code >= SMS_FIRST_PROGRAM_COMMAND ? "PROGRAM_COMMAND" : "UNKNOWN";
}

const char* sms_result_text(sms_result result)
{
    static const char* const texts[SMS_RESULTS] = {"accepted",
                                                   "refused: not a command of cFS",
                                                   "refused: wrong checksum",
                                                   "refused: unknown function code",
                                                   "refused: wrong length",
                                                   "refused: not in this run",
                                                   "refused: value out of range",
                                                   "refused: another mode is in force",
                                                   "refused: by the program"};
    return texts[result];
}

static size_t telemetry(uint16_t id, uint16_t* count, sms_cfs_time time, const void* data, size_t octets, uint8_t* out)
{
    memcpy(out + SMS_CFS_TELEMETRY_HEADER, data, octets);
    octets += SMS_CFS_TELEMETRY_HEADER;
    sms_cfs_telemetry_header(out, id, (*count)++, time, octets);
    return octets;
}

size_t sms_adapter_housekeeping(sms_adapter* adapter, uint32_t heartbeat, sms_cfs_time time, uint8_t* out)
{
    sms_housekeeping data;
    memset(&data, 0, sizeof data);
    data.accepted = adapter->accepted;
    data.refused = adapter->refused;
    data.heartbeat = heartbeat;
    data.mode = adapter->mode;
    data.enabled = adapter->enabled;
    data.last_code = adapter->last_code;
    data.last_result = adapter->last_result;
    data.version = SMS_ADAPTER_VERSION;
    return telemetry(adapter->table.housekeeping_id, &adapter->housekeeping_count, time, &data, sizeof data, out);
}

size_t sms_adapter_monitor(sms_adapter* adapter, const sms_monitor* monitor, sms_cfs_time time, uint8_t* out)
{
    return telemetry(adapter->table.monitor_id, &adapter->monitor_count, time, monitor, sizeof *monitor, out);
}

size_t sms_adapter_event(sms_adapter* adapter, sms_event_kind kind, const char* text, sms_cfs_time time, uint8_t* out)
{
    sms_event data;
    memset(&data, 0, sizeof data);
    data.number = ++adapter->events;
    data.kind = (uint32_t)kind;
    strncpy(data.text, text, sizeof data.text - 1);
    return telemetry(adapter->table.event_id, &adapter->event_count, time, &data, sizeof data, out);
}

size_t sms_adapter_parameter(sms_adapter* adapter, uint32_t number, double value, sms_cfs_time time, uint8_t* out)
{
    sms_parameter data;
    data.number = number;
    data.of = adapter->table.parameters;
    data.value = value;
    return telemetry(adapter->table.parameter_id, &adapter->parameter_count, time, &data, sizeof data, out);
}
