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

// The C++ starter's glue: the C harness (host/fsw_host.c, generated/fsw_sil.c) calls fsw_init(),
// fsw_reset() and fsw_step(); FSW_FLIGHT_SOFTWARE(Class) at the end of fsw_starter.cpp passes them to one
// object of your class. An exception that leaves your code ends the run with its text (SIL_CONTRACT.md, ERROR).

#ifndef FSW_STARTER_HPP
#define FSW_STARTER_HPP

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <initializer_list>
#include <memory>
#include <string>
#include <vector>

extern "C" {
#include "fsw_adapter.h"
#include "fsw_ports.h"
#include "fsw_scheduler.h"
#include "fsw_sil.h"
}

namespace fsw {

/*! @brief The inputs as last written by the simulation, and which were written. */
static FswAdapterInputs &inputs = fsw_adapter_inputs;
static FswAdapterInputFlags &inputsWritten = fsw_adapter_inputs_written;
/*! @brief The actuator commands you set, and the flag of each. */
static FswAdapterOutputs &outputs = fsw_adapter_outputs;
static FswAdapterOutputFlags &outputsWritten = fsw_adapter_outputs_written;
/*! @brief Telemetry compared with the built-in modules (optional), and the flag of each. */
static FswAdapterTelemetry &telemetry = fsw_adapter_telemetry;
static FswAdapterTelemetryFlags &telemetryWritten = fsw_adapter_telemetry_written;

static std::vector<FswCommand> commands;
static bool commandsSet = false;

/*! @brief What your class implements; one object lives per run. */
class FlightSoftware {
public:
    virtual ~FlightSoftware() = default;
    /*!
     * @brief Called once, after the simulation's own reset.
     * @param time_s the simulation time [s]
     */
    virtual void reset(double time_s) = 0;
    /*!
     * @brief Called once per step.
     * @param time_s the simulation time [s]
     */
    virtual void step(double time_s) = 0;
    /*!
     * @brief Runs a command of setCommands(), right before the step it is due at.
     * @param name the command's name
     * @param arguments its numbers, as many as you declared
     * @param time_s the simulation time [s]
     * @return empty when taken, else the reason why not
     */
    virtual std::string command(const std::string &name, const std::vector<double> &arguments, double time_s)
    {
        (void)arguments;
        (void)time_s;
        return "no command " + name;
    }
};

/*!
 * @brief Declares the commands your class takes; call it in its constructor. It also turns on fsw_event(),
 * so call it with {} for events alone. The names must be literals.
 */
inline void setCommands(std::initializer_list<FswCommand> list)
{
    commands.assign(list.begin(), list.end());
    commandsSet = true;
}

/*! @brief Runs `call` and ends the program, telling the simulation why, when it throws. */
template <typename Call> void guarded(Call call)
{
    const char *reason = "the flight software threw an exception that is no std::exception";
    try {
        call();
        return;
    } catch (const std::exception &error) {
        std::fprintf(stderr, "exception: %s\n", error.what());
        fsw_sil_report_error(error.what());
    } catch (...) {
        std::fprintf(stderr, "%s\n", reason);
        fsw_sil_report_error(reason);
    }
    std::exit(70);
}

} // namespace fsw

/*! @brief Defines what the C harness calls, on one object of `Class` (a fsw::FlightSoftware). */
#define FSW_FLIGHT_SOFTWARE(Class) \
    static std::unique_ptr<fsw::FlightSoftware> fswStarterObject; \
    static int fswStarterCommand(uint64_t timeNs, const char *name, const double *arguments, uint32_t count, \
                                 char *reply, size_t replySize) \
    { \
        std::string refusal; \
        fsw::guarded([&] { \
            refusal = fswStarterObject->command(name, std::vector<double>(arguments, arguments + count), \
                                                static_cast<double>(timeNs) / 1.0e9); \
        }); \
        std::snprintf(reply, replySize, "%s", refusal.c_str()); \
        return refusal.empty() ? 0 : 1; \
    } \
    const char fsw_config_digest[] = \
        "0000000000000000000000000000000000000000000000000000000000000000"; \
    extern "C" void fsw_init(void) \
    { \
        fsw_adapter_clear(); \
        fsw::guarded([] { fswStarterObject.reset(new Class()); }); \
        if (fsw::commandsSet) { \
            fsw_set_commands(fsw::commands.data(), fsw::commands.size(), fswStarterCommand); \
        } \
    } \
    extern "C" void fsw_reset(uint64_t timeNs) \
    { \
        fsw::guarded([timeNs] { fswStarterObject->reset(static_cast<double>(timeNs) / 1.0e9); }); \
    } \
    extern "C" void fsw_step(uint64_t timeNs) \
    { \
        fsw::guarded([timeNs] { fswStarterObject->step(static_cast<double>(timeNs) / 1.0e9); }); \
    }

#endif
