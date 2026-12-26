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
 * Running the exported flight software (fsw_scheduler.c, generated):
 *
 *   fsw_init();                 parameters, SelfInit, constants, connections
 *   (write the inputs that were written at Reset)
 *   fsw_reset(0);               Reset of every module, in order
 *   each step at time t:        write the inputs, then fsw_step(t), then read the outputs
 *
 * This is the order Basilisk runs the same modules in: InitializeSimulation()
 * (SelfInit, then Reset) and one task step per call.
 */

#ifndef FSW_SCHEDULER_H
#define FSW_SCHEDULER_H

#include <stddef.h>
#include <stdint.h>

/*! @brief The step of the one rate group, in nanoseconds. */
extern const uint64_t fsw_rate_ns;

/*! @brief Sets every parameter, calls each module's SelfInit, writes the constants and connects the messages. */
void fsw_init(void);

/*!
 * @brief Calls each module's Reset, in execution order.
 * @param timeNs the simulation time of the reset
 */
void fsw_reset(uint64_t timeNs);

/*!
 * @brief Runs every rate group due at this time, in execution order.
 * @param timeNs the simulation time of the step
 */
void fsw_step(uint64_t timeNs);

/*!
 * @brief Debug telemetry: one line "SMSDBG <timeNs> <name> <value>" on standard output, stamped with the
 * step being run. SpaceMissionStudio plots each name as a series of the run (Software › SIL runs ›
 * Debug). Not part of the SIL contract: the frames are unchanged. A name keeps letters, digits, '_' and
 * '.' (any other character becomes '_') and at most 63 characters. Implemented in fsw_sil.c.
 * @param name the series name
 * @param value the value at this step
 */
void fsw_debug(const char *name, double value);

/*!
 * @brief Sets the time fsw_debug() stamps its lines with; the host calls it before each reset and step.
 * @param timeNs the simulation time of the step being run
 */
void fsw_debug_set_time(uint64_t timeNs);

/*! @brief A command your flight software takes from the simulation (SIL_CONTRACT.md section 10). */
typedef struct {
    const char *name;        /*!< letters, digits, '_' and '.', at most 63 */
    uint32_t argumentCount;  /*!< how many numbers it needs, at most 16 */
    const char *description; /*!< shown to the user; may be NULL */
} FswCommand;

/*!
 * @brief Runs one command; called right before the fsw_step() it is due at.
 * @param timeNs the simulation time of that step
 * @param name the command's name
 * @param arguments its numbers
 * @param count how many: as many as its FswCommand asks for
 * @param reply a buffer for a text to the user, empty at first
 * @param replySize the buffer's size
 * @return 0 when taken; any other value: refused, with the reason in `reply`
 */
typedef int (*FswCommandHandler)(uint64_t timeNs, const char *name, const double *arguments, uint32_t count,
                                 char *reply, size_t replySize);

/*!
 * @brief Declares the commands your flight software takes. Call it in fsw_init(). It also turns on events:
 * with no commands (NULL, 0, NULL) the program only reports events.
 * @param commands the commands, which must stay valid
 * @param count how many
 * @param handler runs them (NULL without commands)
 */
void fsw_set_commands(const FswCommand *commands, size_t count, FswCommandHandler handler);

/*! @brief How serious an event is. */
typedef enum { FSW_EVENT_DEBUG, FSW_EVENT_INFO, FSW_EVENT_WARNING, FSW_EVENT_ERROR } FswSeverity;

/*!
 * @brief Reports an event to the simulation, stamped with the step being run: a mode change, a limit passed.
 * Without fsw_set_commands() it is only printed. At most 256 events per step are sent.
 * @param severity how serious it is
 * @param name the event's name, the same each time (at most 63 characters)
 * @param text what happened (may be NULL)
 */
void fsw_event(FswSeverity severity, const char *name, const char *text);

/*!
 * @brief Runs one command through the program's handler, as the SIL harness and `replay --commands` do.
 * @param timeNs the simulation time of the step it is due at
 * @param name the command's name
 * @param arguments its numbers
 * @param count how many
 * @param reply a buffer for the program's text
 * @param replySize the buffer's size
 * @return 0 when taken
 */
int fsw_run_command(uint64_t timeNs, const char *name, const double *arguments, uint32_t count, char *reply,
                    size_t replySize);

#endif
