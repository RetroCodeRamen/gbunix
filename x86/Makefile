# TanuX PC P0/P1 — confined to x86/. No host libc, no physical disks.

ROOT     := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
BUILD    := $(ROOT)/build
ifeq ($(origin CC),default)
CC       := $(shell $(ROOT)/tools/select-cc.sh)
endif
CC       ?= $(shell $(ROOT)/tools/select-cc.sh)
AS       ?= as
LD       ?= ld
OBJCOPY  ?= objcopy
READELF  ?= readelf

ifeq ($(CC),clang)
CC_TARGET := -target i386-unknown-none-elf
else
CC_TARGET := -m32
endif

CFLAGS   := $(CC_TARGET) -march=i386 -std=gnu11 -ffreestanding -fno-pie -fno-pic \
            -fno-stack-protector -fno-asynchronous-unwind-tables -fno-unwind-tables \
            -fno-builtin -fno-common -Wall -Wextra -Werror -O2 -I$(ROOT)/kernel
ASFLAGS  := --32
LDFLAGS  := -m elf_i386 -nostdlib --build-id=none -z noexecstack

KERNEL_HDRS := $(ROOT)/kernel/io.h $(ROOT)/kernel/serial.h $(ROOT)/kernel/vga.h \
               $(ROOT)/kernel/cpu.h $(ROOT)/kernel/idt.h $(ROOT)/kernel/pic.h \
               $(ROOT)/kernel/pit.h $(ROOT)/kernel/kbd.h

KERNEL_OBJS := $(BUILD)/entry.o $(BUILD)/isr.o $(BUILD)/kmain.o $(BUILD)/vga.o \
               $(BUILD)/serial.o $(BUILD)/kstring.o $(BUILD)/idt.o $(BUILD)/pic.o \
               $(BUILD)/pit.o $(BUILD)/kbd.o

.PHONY: all image kernel boot check-toolchain test smoke clean

all: image

$(BUILD):
	mkdir -p $(BUILD)

check-toolchain: | $(BUILD)
	@command -v $(AS) >/dev/null || { echo "missing assembler: $(AS)"; exit 1; }
	@command -v $(LD) >/dev/null || { echo "missing linker: $(LD)"; exit 1; }
	@command -v $(OBJCOPY) >/dev/null || { echo "missing objcopy: $(OBJCOPY)"; exit 1; }
	@test -n "$(CC)" || { echo "no i386 C compiler selected"; exit 1; }
	@echo "using CC=$(CC) $(CC_TARGET)"

$(BUILD)/boot.o: $(ROOT)/boot/boot.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/boot.elf: $(BUILD)/boot.o $(ROOT)/boot/linker.ld
	$(LD) $(LDFLAGS) -T $(ROOT)/boot/linker.ld -o $@ $<

$(BUILD)/boot.bin: $(BUILD)/boot.elf
	$(OBJCOPY) -O binary --pad-to=0x7E00 $< $@
	@test $$(wc -c < $@) -eq 512 || { echo "boot sector is not 512 bytes"; exit 1; }
	@python3 -c "import pathlib; b=pathlib.Path('$@').read_bytes(); assert b[510]==0x55 and b[511]==0xAA, 'missing boot signature'"

$(BUILD)/entry.o: $(ROOT)/kernel/entry.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/isr.o: $(ROOT)/kernel/isr.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/%.o: $(ROOT)/kernel/%.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/kernel.elf: $(KERNEL_OBJS) $(ROOT)/kernel/linker.ld
	$(LD) $(LDFLAGS) -T $(ROOT)/kernel/linker.ld -o $@ $(KERNEL_OBJS)
	@$(READELF) -h $@ | grep -q 'Class:.*ELF32' || { echo "kernel is not ELF32"; exit 1; }
	@$(READELF) -h $@ | grep -q 'Machine:.*Intel 80386' || { echo "kernel is not i386"; exit 1; }

$(BUILD)/kernel.bin: $(BUILD)/kernel.elf
	$(OBJCOPY) -O binary $< $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert n<=64*512, f'kernel {n} exceeds 64-sector load window'"

image: check-toolchain $(BUILD)/boot.bin $(BUILD)/kernel.bin
	python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); p.write_bytes(bytes(512*2880))"
	dd if=$(BUILD)/boot.bin of=$(BUILD)/gbunix.img conv=notrunc status=none
	dd if=$(BUILD)/kernel.bin of=$(BUILD)/gbunix.img seek=1 conv=notrunc status=none
	@echo "built $(BUILD)/gbunix.img"

boot: $(BUILD)/boot.bin
kernel: $(BUILD)/kernel.elf $(BUILD)/kernel.bin

smoke: image
	$(ROOT)/tests/smoke.sh

test: smoke

clean:
	rm -rf $(BUILD)
