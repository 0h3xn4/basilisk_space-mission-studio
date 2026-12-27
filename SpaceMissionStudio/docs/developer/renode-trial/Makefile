# The board's program: the wheel reference firmware for a Cortex-M4 with its FPU (README.md).
PYTHON ?= python
CC = arm-none-eabi-gcc
FIRMWARE = ../../../tests/data/fil/rw_reference/rw_firmware.c
FLAGS = -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard -O2 -ffp-contract=off -ffunction-sections \
        -D_POSIX_C_SOURCE=200809L -D_POSIX_TIMERS=1 -D_POSIX_MONOTONIC_CLOCK=1 -Ibuild/generated
LINK = -nostartfiles -T link.ld -Wl,--gc-sections --specs=nano.specs --specs=nosys.specs

build/board.elf: target_main.c link.ld generate.py $(FIRMWARE)
	$(PYTHON) generate.py
	$(CC) $(FLAGS) $(LINK) target_main.c $(FIRMWARE) build/generated/fil_reaction_wheel_ports.c \
	    build/generated/fsw_sil.c -o $@ -lm
	arm-none-eabi-size $@

clean:
	rm -rf build
