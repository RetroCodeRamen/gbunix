# TanuX PC P0/P1/P2a/P2b/P2c/P2d/P2e/P2f — confined to x86/. No host libc, no physical disks.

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
               $(ROOT)/kernel/cpu.h $(ROOT)/kernel/gdt.h $(ROOT)/kernel/idt.h \
               $(ROOT)/kernel/pic.h $(ROOT)/kernel/pit.h $(ROOT)/kernel/kbd.h \
               $(ROOT)/kernel/mmap.h $(ROOT)/kernel/pmm.h $(ROOT)/kernel/paging.h \
               $(ROOT)/kernel/user_probe.h $(ROOT)/kernel/user_ctx.h \
               $(ROOT)/kernel/shell.h

KERNEL_OBJS := $(BUILD)/entry.o $(BUILD)/isr.o $(BUILD)/user_probe_asm.o \
               $(BUILD)/kmain.o $(BUILD)/vga.o $(BUILD)/serial.o $(BUILD)/kstring.o \
               $(BUILD)/gdt.o $(BUILD)/idt.o $(BUILD)/pic.o $(BUILD)/pit.o \
               $(BUILD)/kbd.o $(BUILD)/mmap.o $(BUILD)/pmm.o $(BUILD)/paging.o \
               $(BUILD)/user_probe.o $(BUILD)/user_ctx.o $(BUILD)/shell.o

STAGE2_SECTORS := 4
KERNEL_LBA := 5

.PHONY: all image kernel boot stage2 check-toolchain test smoke memory userprobe userreturn userctx userident userfd clean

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

$(BUILD)/stage2.o: $(ROOT)/boot/stage2.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/stage2.elf: $(BUILD)/stage2.o $(ROOT)/boot/stage2.ld
	$(LD) $(LDFLAGS) -T $(ROOT)/boot/stage2.ld -o $@ $<

$(BUILD)/stage2.bin: $(BUILD)/stage2.elf
	$(OBJCOPY) -O binary $< $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert 0<n<=$(STAGE2_SECTORS)*512, f'stage2 {n} exceeds $(STAGE2_SECTORS)-sector window'"
	@python3 -c "import pathlib; p=pathlib.Path('$@'); b=p.read_bytes(); p.write_bytes(b + bytes($(STAGE2_SECTORS)*512 - len(b)))"

$(BUILD)/entry.o: $(ROOT)/kernel/entry.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/isr.o: $(ROOT)/kernel/isr.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/user_probe_asm.o: $(ROOT)/kernel/user_probe.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/%.o: $(ROOT)/kernel/%.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(CFLAGS) -c $< -o $@

# Keep the P2f demo image inside the 64-sector 32 KiB load window.
$(BUILD)/user_ctx.o: $(ROOT)/kernel/user_ctx.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/kernel.elf: $(KERNEL_OBJS) $(ROOT)/kernel/linker.ld
	$(LD) $(LDFLAGS) -T $(ROOT)/kernel/linker.ld -o $@ $(KERNEL_OBJS)
	@$(READELF) -h $@ | grep -q 'Class:.*ELF32' || { echo "kernel is not ELF32"; exit 1; }
	@$(READELF) -h $@ | grep -q 'Machine:.*Intel 80386' || { echo "kernel is not i386"; exit 1; }

$(BUILD)/kernel.bin: $(BUILD)/kernel.elf
	$(OBJCOPY) -O binary $< $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert n<=64*512, f'kernel {n} exceeds 64-sector load window'"

image: check-toolchain $(BUILD)/boot.bin $(BUILD)/stage2.bin $(BUILD)/kernel.bin
	python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); p.write_bytes(bytes(512*2880))"
	dd if=$(BUILD)/boot.bin of=$(BUILD)/gbunix.img conv=notrunc status=none
	dd if=$(BUILD)/stage2.bin of=$(BUILD)/gbunix.img seek=1 conv=notrunc status=none
	dd if=$(BUILD)/kernel.bin of=$(BUILD)/gbunix.img seek=$(KERNEL_LBA) conv=notrunc status=none
	@python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); b=p.read_bytes(); assert len(b)==512*2880; assert b[510]==0x55 and b[511]==0xAA; k=pathlib.Path('$(BUILD)/kernel.bin').read_bytes(); s=pathlib.Path('$(BUILD)/stage2.bin').read_bytes(); assert b[512:512+len(s)]==s; assert b[$(KERNEL_LBA)*512:$(KERNEL_LBA)*512+len(k)]==k; assert $(KERNEL_LBA)==1+$(STAGE2_SECTORS)"
	@echo "built $(BUILD)/gbunix.img"

boot: $(BUILD)/boot.bin
stage2: $(BUILD)/stage2.bin
kernel: $(BUILD)/kernel.elf $(BUILD)/kernel.bin

smoke: image
	$(ROOT)/tests/smoke.sh

memory: image
	sh $(ROOT)/tests/memory.sh

userprobe: image
	sh $(ROOT)/tests/userprobe.sh

userreturn: image
	sh $(ROOT)/tests/userreturn.sh

userctx: image
	sh $(ROOT)/tests/userctx.sh

userident: image
	sh $(ROOT)/tests/userident.sh

userfd: image
	sh $(ROOT)/tests/userfd.sh

test: smoke memory userprobe userreturn userctx userident userfd

clean:
	rm -rf $(BUILD)
