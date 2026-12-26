/*
 *
 *  SpaceMissionStudio
 *
 *  Licensor: 0h3xn4 (https://github.com/0h3xn4)
 *
 *  Licensed under the EUPL
 *
 *  SPDX-License-Identifier: EUPL-1.2
 *
 *  The European Union Public Licence v. 1.2 is in the files LICENSE
 *  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
 *  of every package. Third-party components, each under its own licence,
 *  are listed in THIRD_PARTY_NOTICES.
 *
 */

/* The board's side of the trial: start-up code, the SIL contract's three
 * transport functions over the serial port, and the harness's clock.
 *
 * It replaces fil_host.c and fsw_transport_pipe.c. The firmware, the glue
 * (fil_<kind>_ports.c) and the protocol (fsw_sil.c) are the files of the
 * host build, unchanged. */
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <errno.h>

#include "fsw_sil.h"
#include "fsw_transport.h"

#define REG(address) (*(volatile uint32_t *)(address))
#define USART1_SR REG(0x40011000u)
#define USART1_DR REG(0x40011004u)
#define USART1_BRR REG(0x40011008u)
#define USART1_CR1 REG(0x4001100Cu)
#define USART2_DR REG(0x40004404u)
#define USART2_CR1 REG(0x4000440Cu)
#define UART_ON ((1u << 13) | (1u << 3) | (1u << 2)) /* the port, sending and receiving */
#define NVIC_ISER1 REG(0xE000E104u)
#define SYSTICK_CSR REG(0xE000E010u)
#define SYSTICK_RVR REG(0xE000E014u)
#define SYSTICK_CVR REG(0xE000E018u)
#define CPACR REG(0xE000ED88u)
#define CORE_HZ 100000000u
#define TICK_CYCLES 1000000u /* 10 ms */
#define TOKEN_SIZE 32u

extern uint32_t _stack_top, _data_load, _data_start, _data_end, _bss_start, _bss_end;
int main(void);

static volatile uint8_t ring[65536];
static volatile uint32_t head, tail;
static volatile uint32_t ticks;

void reset_handler(void)
{
    uint32_t *from = &_data_load, *to = &_data_start;
    CPACR |= 0xFu << 20; /* the FPU on */
    __asm volatile("dsb\n isb");
    while (to < &_data_end) { *to++ = *from++; }
    for (to = &_bss_start; to < &_bss_end;) { *to++ = 0u; }
    (void)main();
    for (;;) { __asm volatile("wfi"); }
}

static void fault(void) { for (;;) { __asm volatile("wfi"); } }
static void systick(void) { ++ticks; }

static void usart1(void)
{
    while (USART1_SR & (1u << 5)) { /* RXNE */
        ring[head] = (uint8_t)USART1_DR;
        head = (head + 1u) % sizeof ring;
    }
}

__attribute__((section(".vectors"), used)) static void (*const vectors[16 + 38])(void) = {
    [0] = (void (*)(void))&_stack_top, [1] = reset_handler, [2] = fault, [3] = fault, [4] = fault, [5] = fault,
    [6] = fault, [15] = systick, [16 + 37] = usart1};

static int uartSend(FswTransport *transport, const void *data, size_t size)
{
    const uint8_t *at = data;
    (void)transport;
    while (size-- > 0u) {
        while (!(USART1_SR & (1u << 7))) { } /* TXE */
        USART1_DR = *at++;
    }
    return 0;
}

static int uartReceive(FswTransport *transport, void *data, size_t size)
{
    uint8_t *at = data;
    (void)transport;
    while (size > 0u) {
        __asm volatile("cpsid i");
        if (tail == head) {
            __asm volatile("wfi\n cpsie i\n isb"); /* sleep until the port or the tick interrupts */
            continue;
        }
        __asm volatile("cpsie i");
        *at++ = ring[tail];
        tail = (tail + 1u) % sizeof ring;
        --size;
    }
    return 0;
}

static void uartClose(FswTransport *transport) { (void)transport; }

/* The harness times each step with this clock: the board's, from the core's own cycle counter. */

int clock_gettime(clockid_t clock, struct timespec *now)
{
    uint32_t before, count;
    uint64_t cycles;
    (void)clock;
    do { before = ticks; count = SYSTICK_CVR; } while (before != ticks);
    cycles = (uint64_t)before * TICK_CYCLES + (TICK_CYCLES - 1u - count);
    now->tv_sec = (time_t)(cycles / CORE_HZ);
    now->tv_nsec = (long)((cycles % CORE_HZ) * (1000000000u / CORE_HZ));
    return 0;
}

/* newlib's memory for the harness's frame buffers. */
void *_sbrk(ptrdiff_t size)
{
    extern char end;
    static char *top = &end;
    char *old = top;
    if (top + size > (char *)&_stack_top - 16384) { errno = ENOMEM; return (void *)-1; }
    top += size;
    return old;
}

int main(void)
{
    static char token[TOKEN_SIZE + 1u];
    static char error[256];
    int status;
    FswTransport transport = {uartSend, uartReceive, uartClose, 0};
    SYSTICK_RVR = TICK_CYCLES - 1u;
    SYSTICK_CVR = 0u;
    SYSTICK_CSR = 7u;
    USART1_BRR = 0x45u;
    USART1_CR1 = UART_ON | (1u << 5); /* and an interrupt for each byte received */
    USART2_CR1 = UART_ON;
    NVIC_ISER1 = 1u << (37 - 32);
    USART2_DR = 'R'; /* ready: the host sends nothing before this */
    if (uartReceive(&transport, token, TOKEN_SIZE) != 0) { return 1; } /* renode_host.py sends it: no environment here */
    status = fsw_sil_serve(&transport, token, error, sizeof error);
    USART2_DR = (uint32_t)('0' + status); /* done: renode_host.py ends with this status */
    return status;
}
