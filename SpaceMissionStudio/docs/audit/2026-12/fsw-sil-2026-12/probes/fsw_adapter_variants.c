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


/* SIL adapter template for sat-1: put your own flight software behind the same ports as
 * the export, then build fsw_adapter_host and run it from SpaceMissionStudio (Run in SIL mode)
 * or with `fsw_adapter_host replay ...`. ADAPTER_GUIDE.md walks through it. As generated it builds and runs,
 * but sets no command: the simulation then holds the actuators at zero and reports the outputs missing.
 *
 * Inputs (fsw_adapter_inputs.<name>; fsw_adapter_inputs_written.<name> is 1 once written):
 *     simpleNav_transOutMsg                        NavTransMsgPayload
 *     simpleNav_attOutMsg                          NavAttMsgPayload
 * Outputs (set fsw_adapter_outputs.<name> and fsw_adapter_outputs_written.<name> = 1):
 *     mrpFeedback_cmdTorqueOutMsg                  CmdTorqueBodyMsgPayload
 * Telemetry (optional, same pattern with fsw_adapter_telemetry):
 *     hillPoint_attRefOutMsg                       AttRefMsgPayload
 *     attTrackingError_attGuidOutMsg               AttGuidMsgPayload
 *     mrpFeedback_intFeedbackTorqueOutMsg          CmdTorqueBodyMsgPayload
 */

#include <string.h>
#include <stdio.h>
#ifndef VARIANT
#define VARIANT 0
#endif

#include "fsw_adapter.h"
#include "fsw_ports.h"
#include "fsw_scheduler.h"

/* Your flight software's name, as the simulation shows it. */
const char fsw_spacecraft_name[] = "adapter template";
/* 64 zeros: this flight software was not exported from a SpaceMissionStudio scenario. */
const char fsw_config_digest[] = "0000000000000000000000000000000000000000000000000000000000000000";
/* The step your flight software runs at; the simulation refuses a different one. */
const uint64_t fsw_rate_ns = 100000000ULL;

void fsw_init(void)
{
    fsw_adapter_clear();
    /* Initialise your flight software here. */
}

void fsw_reset(uint64_t timeNs)
{
    (void)timeNs;
    /* Reset your flight software; fsw_adapter_inputs holds the inputs written at reset. */
}

void fsw_step(uint64_t timeNs)
{
    const NavAttMsgPayload *nav = &fsw_adapter_inputs.simpleNav_attOutMsg;
    double t = (double)timeNs * 1e-9; /* [s] */
    if (VARIANT == 1 && t > 100.0) { volatile int *p = 0; *p = 1; }
    if (VARIANT == 2 && t > 50.0) { for (;;) {} }
    if (VARIANT == 3) {
        for (int i = 0; i < 3; ++i) {
            fsw_adapter_outputs.mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[i] =
                -0.5 * nav->sigma_BN[i] - 3.0 * nav->omega_BN_B[i]; /* [N*m] */
        }
        fsw_adapter_outputs_written.mrpFeedback_cmdTorqueOutMsg = 1;
        if (timeNs % 60000000000ULL == 0) { printf("t=%.0f s sigma0=%.4f\n", t, nav->sigma_BN[0]); fflush(stdout); }
    }
    /* 1. Read this step's inputs from fsw_adapter_inputs.
     * 2. Run one step of your flight software.
     * 3. Set each command in fsw_adapter_outputs and its flag in fsw_adapter_outputs_written. */
}
