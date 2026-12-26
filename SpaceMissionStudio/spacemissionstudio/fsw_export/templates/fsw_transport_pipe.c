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

/*
 * Pipe transport for the SIL contract (fsw_transport.h, SIL_CONTRACT.md
 * section 2): the address "pipe:<read>,<write>" names two handles that the
 * simulation opened and the program inherited. The program reads the
 * simulation's frames from <read> and writes its own to <write>. No socket
 * is opened, so the link needs no network at all.
 *
 * The two handles are never standard input or output: the simulation gives
 * other numbers, and this file refuses 0, 1 and 2. So whatever the program
 * prints goes to its log, never into the frame stream. The handles are
 * marked close-on-exec, so a program that the flight software starts does
 * not inherit the link.
 *
 * POSIX: two file descriptors. Windows: two HANDLE values in decimal.
 */

#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "fsw_transport.h"

#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <signal.h>
#include <unistd.h>
#endif

/* Both handles in one value: the read handle in the low half, the write handle in the high half. */
#define FSW_PIPE_PACK(readEnd, writeEnd) ((long long)(((unsigned long long)(uint32_t)(writeEnd) << 32) | (uint32_t)(readEnd)))
#define FSW_PIPE_READ(handle) ((uint32_t)((unsigned long long)(handle) & 0xFFFFFFFFULL))
#define FSW_PIPE_WRITE(handle) ((uint32_t)((unsigned long long)(handle) >> 32))
#define FSW_PIPE_CLOSED ((long long)-1)

static int pipeSend(FswTransport *transport, const void *data, size_t size)
{
    const char *at = (const char *)data;
    if (transport->handle == FSW_PIPE_CLOSED) {
        return -1;
    }
    while (size > 0) {
        size_t chunk = size > 65536 ? 65536 : size;
#ifdef _WIN32
        DWORD sent = 0;
        HANDLE out = (HANDLE)(uintptr_t)FSW_PIPE_WRITE(transport->handle);
        if (!WriteFile(out, at, (DWORD)chunk, &sent, NULL) || sent == 0) {
            return -1;
        }
#else
        ssize_t sent = write((int)FSW_PIPE_WRITE(transport->handle), at, chunk);
        if (sent <= 0) {
            if (sent < 0 && errno == EINTR) {
                continue;
            }
            return -1;
        }
#endif
        at += sent;
        size -= (size_t)sent;
    }
    return 0;
}

static int pipeReceive(FswTransport *transport, void *data, size_t size)
{
    char *at = (char *)data;
    if (transport->handle == FSW_PIPE_CLOSED) {
        return -1;
    }
    while (size > 0) {
        size_t chunk = size > 65536 ? 65536 : size;
#ifdef _WIN32
        DWORD got = 0;
        HANDLE in = (HANDLE)(uintptr_t)FSW_PIPE_READ(transport->handle);
        if (!ReadFile(in, at, (DWORD)chunk, &got, NULL) || got == 0) {
            return -1;
        }
#else
        ssize_t got = read((int)FSW_PIPE_READ(transport->handle), at, chunk);
        if (got <= 0) {
            if (got < 0 && errno == EINTR) {
                continue;
            }
            return -1;
        }
#endif
        at += got;
        size -= (size_t)got;
    }
    return 0;
}

/*
 * Closes the write end first, so the simulation sees the end of the stream
 * after the last frame, then the read end. A pipe keeps what was written
 * until it is read, so no frame is lost (unlike a socket, see
 * fsw_transport_socket.c).
 */
static void pipeClose(FswTransport *transport)
{
    if (transport->handle == FSW_PIPE_CLOSED) {
        return;
    }
#ifdef _WIN32
    CloseHandle((HANDLE)(uintptr_t)FSW_PIPE_WRITE(transport->handle));
    CloseHandle((HANDLE)(uintptr_t)FSW_PIPE_READ(transport->handle));
#else
    close((int)FSW_PIPE_WRITE(transport->handle));
    close((int)FSW_PIPE_READ(transport->handle));
#endif
    transport->handle = FSW_PIPE_CLOSED;
}

/* One handle number of the address: decimal, more than 2, and below 2^32. */
static int parseHandle(const char *text, const char **end, unsigned long long *value)
{
    char *stop = NULL;
    unsigned long long parsed;
    if (*text < '0' || *text > '9') {
        return -1;
    }
    errno = 0;
    parsed = strtoull(text, &stop, 10);
    if (errno != 0 || stop == text || parsed <= 2ULL || parsed > 0xFFFFFFFFULL) {
        return -1;
    }
    *end = stop;
    *value = parsed;
    return 0;
}

int fsw_transport_pipe_connect(FswTransport *transport, const char *handles, char *error, size_t errorSize)
{
    unsigned long long readEnd = 0;
    unsigned long long writeEnd = 0;
    const char *at = handles;
    if (parseHandle(at, &at, &readEnd) != 0 || *at != ',' || parseHandle(at + 1, &at, &writeEnd) != 0
        || *at != '\0' || readEnd == writeEnd) {
        snprintf(error, errorSize,
                 "pipe address \"%s\" is not <read>,<write> with two different handle numbers above 2", handles);
        return -1;
    }
#ifdef _WIN32
    {
        DWORD flags = 0;
        HANDLE in = (HANDLE)(uintptr_t)readEnd;
        HANDLE out = (HANDLE)(uintptr_t)writeEnd;
        if (!GetHandleInformation(in, &flags) || !GetHandleInformation(out, &flags)) {
            snprintf(error, errorSize, "pipe handles %llu and %llu were not inherited", readEnd, writeEnd);
            return -1;
        }
        SetHandleInformation(in, HANDLE_FLAG_INHERIT, 0);
        SetHandleInformation(out, HANDLE_FLAG_INHERIT, 0);
    }
#else
    if (fcntl((int)readEnd, F_GETFD) == -1 || fcntl((int)writeEnd, F_GETFD) == -1) {
        snprintf(error, errorSize, "pipe handles %llu and %llu were not inherited", readEnd, writeEnd);
        return -1;
    }
    fcntl((int)readEnd, F_SETFD, FD_CLOEXEC);
    fcntl((int)writeEnd, F_SETFD, FD_CLOEXEC);
    /* A write after the simulation has gone fails with EPIPE instead of ending the program. */
    signal(SIGPIPE, SIG_IGN);
#endif
    transport->send = pipeSend;
    transport->receive = pipeReceive;
    transport->close = pipeClose;
    transport->handle = FSW_PIPE_PACK(readEnd, writeEnd);
    return 0;
}
