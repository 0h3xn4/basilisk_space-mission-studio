/*
 ISC License

 Copyright (c) 2026, Autonomous Vehicle Systems Lab, University of Colorado at Boulder

 Permission to use, copy, modify, and/or distribute this software for any
 purpose with or without fee is hereby granted, provided that the above
 copyright notice and this permission notice appear in all copies.

 THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
 WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
 MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
 ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
 WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
 ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
 OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
*/

/* The SIL contract, versions 1 to 3, flight-software side (fsw_sil.h, SIL_CONTRACT.md). */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "fsw_ports.h"
#include "fsw_scheduler.h"
#include "fsw_sil.h"

#ifdef _WIN32
#include <windows.h>
#else
#include <time.h>
#endif

#define HEADER_SIZE 28u
#define MAX_PAYLOAD (16u * 1024u * 1024u)
#define TOKEN_LENGTH 32u
#define DIGEST_LENGTH 64u

enum { HELLO = 1, HELLO_ACK = 2, RESET = 3, RESET_ACK = 4, STEP = 5, OUTPUT = 6, ERROR_FRAME = 7, BYE = 8,
       COMMAND = 9, COMMAND_ACK = 10, EVENT = 11 };

#define MAX_COMMAND_ARGUMENTS 16u
#define MAX_COMMANDS 1024u
#define MAX_STEP_EVENTS 256u

typedef struct {
    uint8_t *data;
    size_t size;
    size_t capacity;
} Buffer;

static FswTransport *activeTransport = NULL;
static uint32_t nextSeq = 0;
static uint32_t sessionVersion = FSW_SIL_CONTRACT_VERSION; /* 3 with commands, 2 with a variable port, else 1 */
static Buffer portScratch = {NULL, 0, 0};                    /* one variable input port's 4 + size bytes */

static const FswCommand *commandTable = NULL;
static size_t commandCount = 0;
static FswCommandHandler commandHandler = NULL;
static int commandsSet = 0;
static Buffer eventQueue = {NULL, 0, 0}; /* the step's events: time (8), payload size (4), payload */
static uint32_t eventsQueued = 0;

static uint32_t crc32Of(const uint8_t *data, size_t size)
{
    static uint32_t table[256];
    static int ready = 0;
    uint32_t crc = 0xFFFFFFFFu;
    size_t i;
    if (!ready) {
        uint32_t n, k;
        for (n = 0; n < 256; n++) {
            uint32_t c = n;
            for (k = 0; k < 8; k++) {
                c = (c & 1u) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
            }
            table[n] = c;
        }
        ready = 1;
    }
    for (i = 0; i < size; i++) {
        crc = table[(crc ^ data[i]) & 0xFFu] ^ (crc >> 8);
    }
    return crc ^ 0xFFFFFFFFu;
}

static uint64_t monotonicNs(void)
{
#ifdef _WIN32
    LARGE_INTEGER frequency, counter;
    QueryPerformanceFrequency(&frequency);
    QueryPerformanceCounter(&counter);
    return (uint64_t)((double)counter.QuadPart * 1.0e9 / (double)frequency.QuadPart);
#else
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (uint64_t)now.tv_sec * 1000000000ULL + (uint64_t)now.tv_nsec;
#endif
}

static void put16(uint8_t *at, uint32_t v) { at[0] = (uint8_t)v; at[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *at, uint32_t v) { put16(at, v & 0xFFFFu); put16(at + 2, v >> 16); }
static void put64(uint8_t *at, uint64_t v) { put32(at, (uint32_t)v); put32(at + 4, (uint32_t)(v >> 32)); }
static uint32_t get16(const uint8_t *at) { return (uint32_t)at[0] | ((uint32_t)at[1] << 8); }
static uint32_t get32(const uint8_t *at) { return get16(at) | (get16(at + 2) << 16); }
static uint64_t get64(const uint8_t *at) { return (uint64_t)get32(at) | ((uint64_t)get32(at + 4) << 32); }

static int reserve(Buffer *buffer, size_t size)
{
    if (size > buffer->capacity) {
        uint8_t *grown = (uint8_t *)realloc(buffer->data, size);
        if (grown == NULL) {
            return -1;
        }
        buffer->data = grown;
        buffer->capacity = size;
    }
    return 0;
}

static int append(Buffer *buffer, const void *data, size_t size)
{
    if (reserve(buffer, buffer->size + size) != 0) {
        return -1;
    }
    memcpy(buffer->data + buffer->size, data, size);
    buffer->size += size;
    return 0;
}

static int sendFrame(FswTransport *t, uint32_t type, uint32_t seq, uint64_t timeNs, const uint8_t *payload,
                     size_t size)
{
    uint8_t header[HEADER_SIZE];
    memcpy(header, "SMSL", 4);
    put16(header + 4, sessionVersion);
    put16(header + 6, type);
    put32(header + 8, seq);
    put32(header + 12, (uint32_t)size);
    put64(header + 16, timeNs);
    put32(header + 24, crc32Of(payload, size));
    if (t->send(t, header, HEADER_SIZE) != 0) {
        return -1;
    }
    return size > 0 ? t->send(t, payload, size) : 0;
}

static void sendError(FswTransport *t, const char *message)
{
    sendFrame(t, ERROR_FRAME, nextSeq++, 0, (const uint8_t *)message, strlen(message));
}

/* Reads one frame into payload; 0 on success, FSW_SIL_LINK_FAILED or FSW_SIL_PROTOCOL_ERROR with the reason. */
static int receiveFrame(FswTransport *t, uint32_t *type, uint32_t *seq, uint64_t *timeNs, Buffer *payload,
                        char *error, size_t errorSize)
{
    uint8_t header[HEADER_SIZE];
    uint32_t version, length;
    if (t->receive(t, header, HEADER_SIZE) != 0) {
        snprintf(error, errorSize, "the simulation closed the link");
        return FSW_SIL_LINK_FAILED;
    }
    if (memcmp(header, "SMSL", 4) != 0) {
        snprintf(error, errorSize, "received a frame without the SMSL magic");
        return FSW_SIL_PROTOCOL_ERROR;
    }
    version = get16(header + 4);
    if (version != sessionVersion) {
        snprintf(error, errorSize, "the simulation speaks SIL contract version %u, this flight software %u",
                 (unsigned)version, (unsigned)sessionVersion);
        return FSW_SIL_PROTOCOL_ERROR;
    }
    *type = get16(header + 6);
    *seq = get32(header + 8);
    length = get32(header + 12);
    *timeNs = get64(header + 16);
    if (length > MAX_PAYLOAD) {
        snprintf(error, errorSize, "frame payload of %lu bytes is over the limit", (unsigned long)length);
        return FSW_SIL_PROTOCOL_ERROR;
    }
    if (reserve(payload, length > 0 ? length : 1) != 0) {
        snprintf(error, errorSize, "out of memory");
        return FSW_SIL_PROTOCOL_ERROR;
    }
    payload->size = length;
    if (length > 0 && t->receive(t, payload->data, length) != 0) {
        snprintf(error, errorSize, "the simulation closed the link inside a frame");
        return FSW_SIL_LINK_FAILED;
    }
    if (crc32Of(payload->data, length) != get32(header + 24)) {
        snprintf(error, errorSize, "frame payload fails its CRC-32");
        return FSW_SIL_PROTOCOL_ERROR;
    }
    return 0;
}

static int appendPort(Buffer *b, const FswPort *port)
{
    uint8_t length, size[4];
    size_t nameLength = strlen(port->name), typeLength = strlen(port->messageType);
    if (nameLength > 255 || typeLength > 255 || strlen(port->layoutHash) != 16) {
        return -1;
    }
    length = (uint8_t)nameLength;
    if (append(b, &length, 1) || append(b, port->name, nameLength)) {
        return -1;
    }
    length = (uint8_t)typeLength;
    put32(size, port->size);
    if (append(b, &length, 1) || append(b, port->messageType, typeLength) || append(b, size, 4)
        || append(b, port->layoutHash, 16)) {
        return -1;
    }
    length = (uint8_t)(port->variable ? 1u : 0u); /* version 2: the port's flags, bit 0 variable */
    return sessionVersion >= FSW_SIL_CONTRACT_VERSION_VARIABLE ? append(b, &length, 1) : 0;
}

/* A length byte and the first 255 bytes of the text (NULL: none). */
static int appendShort(Buffer *b, const char *text)
{
    size_t size = text != NULL ? strlen(text) : 0;
    uint8_t length = (uint8_t)(size < 255u ? size : 255u);
    return append(b, &length, 1) || (length > 0 && append(b, text, length)) ? -1 : 0;
}

/* The commands at the end of a version 3 HELLO. */
static int appendCommands(Buffer *b)
{
    uint8_t field[2];
    size_t i;
    if (commandCount > MAX_COMMANDS) {
        return -1;
    }
    put16(field, (uint32_t)commandCount);
    if (append(b, field, 2)) {
        return -1;
    }
    for (i = 0; i < commandCount; i++) {
        uint8_t arguments = (uint8_t)commandTable[i].argumentCount;
        if (commandTable[i].argumentCount > MAX_COMMAND_ARGUMENTS || appendShort(b, commandTable[i].name)
            || append(b, &arguments, 1) || appendShort(b, commandTable[i].description)) {
            return -1;
        }
    }
    return 0;
}

/* Whether any port is variable: the program then speaks contract version 2 or later. */
static int anyVariable(void)
{
    size_t i;
    for (i = 0; i < fsw_input_port_count; i++) {
        if (fsw_input_ports[i].variable) return 1;
    }
    for (i = 0; i < fsw_output_port_count; i++) {
        if (fsw_output_ports[i].variable) return 1;
    }
    for (i = 0; i < fsw_telemetry_port_count; i++) {
        if (fsw_telemetry_ports[i].variable) return 1;
    }
    return 0;
}

static int buildHello(Buffer *b, const char *token)
{
    uint8_t field[20];
    size_t nameLength = strlen(fsw_spacecraft_name);
    size_t i;
    if (strlen(token) != TOKEN_LENGTH || strlen(fsw_config_digest) != DIGEST_LENGTH || nameLength > 0xFFFFu) {
        return -1;
    }
    put16(field, (uint32_t)nameLength);
    if (append(b, token, TOKEN_LENGTH) || append(b, field, 2) || append(b, fsw_spacecraft_name, nameLength)
        || append(b, fsw_config_digest, DIGEST_LENGTH)) {
        return -1;
    }
    put64(field, fsw_rate_ns);
    put32(field + 8, (uint32_t)fsw_input_port_count);
    put32(field + 12, (uint32_t)fsw_output_port_count);
    put32(field + 16, (uint32_t)fsw_telemetry_port_count);
    if (append(b, field, 20)) {
        return -1;
    }
    for (i = 0; i < fsw_input_port_count; i++) {
        if (appendPort(b, &fsw_input_ports[i])) return -1;
    }
    for (i = 0; i < fsw_output_port_count; i++) {
        if (appendPort(b, &fsw_output_ports[i])) return -1;
    }
    for (i = 0; i < fsw_telemetry_port_count; i++) {
        if (appendPort(b, &fsw_telemetry_ports[i])) return -1;
    }
    return sessionVersion >= FSW_SIL_CONTRACT_VERSION_COMMANDS ? appendCommands(b) : 0;
}

/* One variable input port at `at`: a written flag, then (when 1) a uint32_t length of at most the port's size
 * and that many bytes. Writes it as length and bytes, zeros after them; the bytes it took, or 0 when wrong. */
static size_t applyVariable(const Buffer *payload, size_t at, const FswPort *port, uint64_t timeNs)
{
    uint32_t length;
    if (payload->data[at] == 0u) {
        return 1u;
    }
    if (at + 5u > payload->size) {
        return 0u;
    }
    length = get32(payload->data + at + 1);
    if (length > port->size || at + 5u + length > payload->size || reserve(&portScratch, 4u + port->size) != 0) {
        return 0u;
    }
    memset(portScratch.data, 0, 4u + port->size);
    put32(portScratch.data, length);
    memcpy(portScratch.data + 4, payload->data + at + 5, length);
    port->write(portScratch.data, timeNs);
    return 5u + length;
}

/* Writes the written inputs of a RESET or STEP payload; -1 when its size is wrong. */
static int applyInputs(const Buffer *payload, uint64_t timeNs)
{
    size_t i, at = 0;
    for (i = 0; i < fsw_input_port_count; i++) {
        const FswPort *port = &fsw_input_ports[i];
        if (at >= payload->size || payload->data[at] > 1u) {
            return -1;
        }
        if (port->variable) {
            size_t taken = applyVariable(payload, at, port, timeNs);
            if (taken == 0u) {
                return -1;
            }
            at += taken;
            continue;
        }
        if (at + 1u + port->size > payload->size) {
            return -1;
        }
        if (payload->data[at] == 1u) {
            port->write(payload->data + at + 1, timeNs);
        }
        at += 1u + port->size;
    }
    return at == payload->size ? 0 : -1;
}

static int appendOutputs(Buffer *b, const FswPort *ports, size_t count, Buffer *scratch)
{
    size_t i;
    for (i = 0; i < count; i++) {
        uint8_t written;
        size_t room = ports[i].size + (ports[i].variable ? 4u : 0u);
        if (reserve(scratch, room > 0 ? room : 1) != 0) {
            return -1;
        }
        memset(scratch->data, 0, room);
        written = (uint8_t)(ports[i].read(scratch->data) ? 1 : 0);
        if (ports[i].variable) { /* version 2: the flag, then the length and the bytes when written */
            uint32_t length = get32(scratch->data);
            length = length < ports[i].size ? length : ports[i].size;
            put32(scratch->data, length);
            if (append(b, &written, 1) || (written && append(b, scratch->data, 4u + length))) {
                return -1;
            }
            continue;
        }
        if (!written) {
            memset(scratch->data, 0, ports[i].size);
        }
        if (append(b, &written, 1) || append(b, scratch->data, ports[i].size)) {
            return -1;
        }
    }
    return 0;
}

static int fail(FswTransport *t, int status, const char *reason, char *error, size_t errorSize)
{
    snprintf(error, errorSize, "%s", reason);
    if (status == FSW_SIL_PROTOCOL_ERROR) {
        sendError(t, reason);
    }
    return status;
}

static uint64_t debugTimeNs = 0;

void fsw_debug_set_time(uint64_t timeNs)
{
    debugTimeNs = timeNs;
}

void fsw_debug(const char *name, double value)
{
    char clean[64];
    size_t i = 0;

    for (; name != NULL && name[i] != '\0' && i < sizeof clean - 1; i++) {
        char c = name[i];
        int keep = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '.';
        clean[i] = keep ? c : '_';
    }
    clean[i] = '\0';
    printf("SMSDBG %llu %s %.17g\n", (unsigned long long)debugTimeNs, i ? clean : "_", value);
}

void fsw_set_commands(const FswCommand *commands, size_t count, FswCommandHandler handler)
{
    commandTable = commands;
    commandCount = commands != NULL ? count : 0;
    commandHandler = handler;
    commandsSet = 1;
}

static void printEvent(uint32_t severity, const char *name, int nameSize, const char *text, int textSize)
{
    static const char *const words[] = {"debug", "info", "warning", "error"};
    printf("event %s %.*s%s%.*s\n", words[severity & 3u], nameSize, name, textSize > 0 ? ": " : "", textSize, text);
}

void fsw_event(FswSeverity severity, const char *name, const char *text)
{
    uint8_t head[13];
    size_t start = eventQueue.size;
    const char *what = name != NULL ? name : "";
    const char *body = text != NULL ? text : "";
    size_t bodySize = strlen(body) < 2000u ? strlen(body) : 2000u;

    if (activeTransport == NULL) { /* replay, or a program without the simulation */
        printEvent((uint32_t)severity, what, (int)strlen(what), body, (int)bodySize);
        return;
    }
    if (eventsQueued == MAX_STEP_EVENTS) {
        severity = FSW_EVENT_WARNING;
        what = "events_lost";
        body = "more than 256 events in one step";
        bodySize = strlen(body);
    } else if (eventsQueued > MAX_STEP_EVENTS) {
        return;
    }
    put64(head, debugTimeNs);
    put32(head + 8, 0);
    head[12] = (uint8_t)((uint32_t)severity & 3u);
    if (append(&eventQueue, head, 13) || appendShort(&eventQueue, what) || append(&eventQueue, body, bodySize)) {
        eventQueue.size = start; /* out of memory: this event is lost, the run goes on */
        return;
    }
    put32(eventQueue.data + start + 8, (uint32_t)(eventQueue.size - start - 12u));
    eventsQueued++;
}

/* Sends the events since the last answer, before the next one; prints them in a version 1 or 2 session. */
static int sendEvents(FswTransport *t)
{
    size_t at = 0;
    int status = 0;
    while (at < eventQueue.size && status == 0) {
        const uint8_t *event = eventQueue.data + at;
        uint32_t size = get32(event + 8);
        if (sessionVersion >= FSW_SIL_CONTRACT_VERSION_COMMANDS) {
            status = sendFrame(t, EVENT, nextSeq++, get64(event), event + 12, size);
        } else {
            printEvent(event[12], (const char *)event + 14, event[13], (const char *)event + 14 + event[13],
                       (int)(size - 2u - event[13]));
        }
        at += 12u + size;
    }
    eventQueue.size = 0;
    eventsQueued = 0;
    return status;
}

int fsw_run_command(uint64_t timeNs, const char *name, const double *arguments, uint32_t count, char *reply,
                    size_t replySize)
{
    size_t i;
    reply[0] = '\0';
    for (i = 0; i < commandCount; i++) {
        if (strcmp(commandTable[i].name, name) == 0) {
            if (commandTable[i].argumentCount != count || commandHandler == NULL) {
                snprintf(reply, replySize, "takes %u numbers, got %u", (unsigned)commandTable[i].argumentCount,
                         (unsigned)count);
                return 1;
            }
            return commandHandler(timeNs, name, arguments, count, reply, replySize);
        }
    }
    snprintf(reply, replySize, "unknown command");
    return 1;
}

/* Runs a COMMAND frame's command and answers it; 0, or the session's end status with the reason. */
static int serveCommand(FswTransport *t, uint32_t seq, uint64_t timeNs, const Buffer *in, char *error,
                        size_t errorSize)
{
    char name[256], reply[512];
    double arguments[MAX_COMMAND_ARGUMENTS] = {0.0};
    uint8_t answer[1 + sizeof reply];
    uint32_t i, count;
    size_t length = in->size > 0 ? in->data[0] : 0u;

    if (in->size < length + 2u || in->data[length + 1u] > MAX_COMMAND_ARGUMENTS
        || in->size != length + 2u + 8u * in->data[length + 1u]) {
        return fail(t, FSW_SIL_PROTOCOL_ERROR, "COMMAND has the wrong size", error, errorSize);
    }
    memcpy(name, in->data + 1, length);
    name[length] = '\0';
    count = in->data[length + 1u];
    for (i = 0; i < count; i++) {
        uint64_t bits = get64(in->data + length + 2u + 8u * i);
        memcpy(&arguments[i], &bits, 8);
    }
    fsw_debug_set_time(timeNs);
    answer[0] = (uint8_t)(fsw_run_command(timeNs, name, arguments, count, reply, sizeof reply) == 0 ? 0 : 1);
    reply[sizeof reply - 1u] = '\0';
    memcpy(answer + 1, reply, strlen(reply));
    if (sendEvents(t) != 0 || sendFrame(t, COMMAND_ACK, seq, timeNs, answer, 1u + strlen(reply)) != 0) {
        return fail(t, FSW_SIL_LINK_FAILED, "cannot send COMMAND_ACK", error, errorSize);
    }
    return 0;
}

int fsw_sil_serve(FswTransport *t, const char *token, char *error, size_t errorSize)
{
    Buffer in = {NULL, 0, 0}, out = {NULL, 0, 0}, scratch = {NULL, 0, 0};
    uint32_t type, seq;
    uint64_t timeNs;
    int status, reset = 0;

    activeTransport = t;
    nextSeq = 0;
    eventQueue.size = 0;
    eventsQueued = 0;
    sessionVersion = anyVariable() ? FSW_SIL_CONTRACT_VERSION_VARIABLE : FSW_SIL_CONTRACT_VERSION;
    if (token == NULL || strlen(token) != TOKEN_LENGTH) {
        status = fail(t, FSW_SIL_PROTOCOL_ERROR, "no 32-character session token in " FSW_SIL_TOKEN_ENV, error,
                      errorSize);
        goto done;
    }
    fsw_debug_set_time(0);
    fsw_init(); /* before HELLO, which carries the commands it declares */
    if (commandsSet) {
        sessionVersion = FSW_SIL_CONTRACT_VERSION_COMMANDS;
    }
    if (buildHello(&out, token) != 0 || sendFrame(t, HELLO, nextSeq++, 0, out.data, out.size) != 0) {
        status = fail(t, FSW_SIL_LINK_FAILED, "cannot send HELLO", error, errorSize);
        goto done;
    }
    status = receiveFrame(t, &type, &seq, &timeNs, &in, error, errorSize);
    if (status != 0) {
        if (status == FSW_SIL_PROTOCOL_ERROR) {
            sendError(t, error);
        }
        goto done;
    }
    if (type == ERROR_FRAME) {
        snprintf(error, errorSize, "the simulation refused this flight software: %.*s", (int)in.size,
                 (const char *)in.data);
        status = FSW_SIL_REFUSED;
        goto done;
    }
    if (type != HELLO_ACK) {
        status = fail(t, FSW_SIL_PROTOCOL_ERROR, "expected HELLO_ACK after HELLO", error, errorSize);
        goto done;
    }

    for (;;) {
        status = receiveFrame(t, &type, &seq, &timeNs, &in, error, errorSize);
        if (status != 0) {
            if (status == FSW_SIL_PROTOCOL_ERROR) {
                sendError(t, error);
            }
            goto done;
        }
        if (type == RESET) {
            if (reset) {
                fsw_init(); /* a second RESET starts the flight software over */
            }
            if (applyInputs(&in, timeNs) != 0) {
                status = fail(t, FSW_SIL_PROTOCOL_ERROR, "RESET payload does not match the input ports", error,
                              errorSize);
                goto done;
            }
            fsw_debug_set_time(timeNs);
            fsw_reset(timeNs);
            reset = 1;
            if (sendEvents(t) != 0 || sendFrame(t, RESET_ACK, seq, timeNs, NULL, 0) != 0) {
                status = fail(t, FSW_SIL_LINK_FAILED, "cannot send RESET_ACK", error, errorSize);
                goto done;
            }
        } else if (type == STEP) {
            uint64_t started, elapsed;
            uint8_t execution[8];
            if (!reset) {
                status = fail(t, FSW_SIL_PROTOCOL_ERROR, "STEP before RESET", error, errorSize);
                goto done;
            }
            if (applyInputs(&in, timeNs) != 0) {
                status = fail(t, FSW_SIL_PROTOCOL_ERROR, "STEP payload does not match the input ports", error,
                              errorSize);
                goto done;
            }
            fsw_debug_set_time(timeNs);
            started = monotonicNs();
            fsw_step(timeNs);
            elapsed = monotonicNs() - started;
            out.size = 0;
            put64(execution, elapsed);
            if (append(&out, execution, 8) || appendOutputs(&out, fsw_output_ports, fsw_output_port_count, &scratch)
                || appendOutputs(&out, fsw_telemetry_ports, fsw_telemetry_port_count, &scratch)) {
                status = fail(t, FSW_SIL_LINK_FAILED, "out of memory", error, errorSize);
                goto done;
            }
            if (sendEvents(t) != 0 || sendFrame(t, OUTPUT, seq, timeNs, out.data, out.size) != 0) {
                status = fail(t, FSW_SIL_LINK_FAILED, "cannot send OUTPUT", error, errorSize);
                goto done;
            }
        } else if (type == COMMAND && reset && sessionVersion >= FSW_SIL_CONTRACT_VERSION_COMMANDS) {
            status = serveCommand(t, seq, timeNs, &in, error, errorSize);
            if (status != 0) {
                goto done;
            }
        } else if (type == BYE) {
            sendFrame(t, BYE, seq, timeNs, NULL, 0);
            status = FSW_SIL_DONE;
            goto done;
        } else if (type == ERROR_FRAME) {
            snprintf(error, errorSize, "the simulation stopped the run: %.*s", (int)in.size, (const char *)in.data);
            status = FSW_SIL_REFUSED;
            goto done;
        } else {
            char reason[96];
            snprintf(reason, sizeof reason, "unexpected frame type %u", (unsigned)type);
            status = fail(t, FSW_SIL_PROTOCOL_ERROR, reason, error, errorSize);
            goto done;
        }
    }
done:
    activeTransport = NULL;
    free(in.data);
    free(out.data);
    free(scratch.data);
    free(portScratch.data);
    portScratch.data = NULL;
    portScratch.capacity = 0;
    free(eventQueue.data);
    eventQueue.data = NULL;
    eventQueue.size = 0;
    eventQueue.capacity = 0;
    return status;
}

void fsw_sil_report_error(const char *message)
{
    if (activeTransport != NULL) {
        FswTransport *t = activeTransport;
        activeTransport = NULL;
        sendError(t, message);
        /* The caller exits next: close now, so the frame is delivered (audit M15). */
        t->close(t);
    }
}
