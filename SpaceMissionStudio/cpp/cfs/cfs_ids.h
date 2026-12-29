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

/* The messages of cFE and of the apps of the cFS bundle that the link itself
 * uses, in the numbers of the sample mission (cFS at 015aaa3). Python has the
 * same in spacemissionstudio/cfs/messages.py. */
#ifndef SMS_CFS_IDS_H
#define SMS_CFS_IDS_H

enum {
    SMS_CFE_TIME_COMMANDS = 0x1805,
    SMS_CFE_TIME_SEND_HOUSEKEEPING = 0x180D,
    SMS_CFE_TIME_HOUSEKEEPING = 0x0805,
    SMS_CFE_EVENT = 0x0808,
    /* function codes of cFE TIME */
    SMS_CFE_TIME_SET = 7,
    SMS_CFE_TIME_ADD_ADJUST = 11,
    SMS_CFE_TIME_SUB_ADJUST = 12,
    /* where the housekeeping of cFE TIME has its counter of commands, one octet */
    SMS_CFE_TIME_COMMAND_COUNTER = 16,
    /* and its flags, two octets in the order of the processor; the bit of a clock without its 1 Hz signal */
    SMS_CFE_TIME_FLAGS = 18,
    SMS_CFE_TIME_FLYWHEEL = 0x4000,
    /* the app SC (stored commands) */
    SMS_SC_COMMANDS = 0x18A9,
    SMS_SC_START_SEQUENCE = 2, /* uint16 number, uint16 0 */
    /* the app LC (limits) looks at its actionpoints: uint16 first, uint16 last, uint16 1: old values become stale, uint16 0 */
    SMS_LC_SAMPLE = 0x18A6
};

#endif
