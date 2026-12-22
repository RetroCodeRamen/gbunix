# TanuX PC P0/P1/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f — confined to x86/. No host libc, no physical disks.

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
               $(ROOT)/kernel/ramdisk.h $(ROOT)/kernel/syscall.h \
               $(ROOT)/kernel/loader.h $(ROOT)/kernel/gshsvc.h \
               $(ROOT)/kernel/ns.h $(ROOT)/kernel/shell.h

KERNEL_OBJS := $(BUILD)/entry.o $(BUILD)/isr.o $(BUILD)/user_probe_asm.o \
               $(BUILD)/kmain.o $(BUILD)/vga.o $(BUILD)/serial.o $(BUILD)/kstring.o \
               $(BUILD)/gdt.o $(BUILD)/idt.o $(BUILD)/pic.o $(BUILD)/pit.o \
               $(BUILD)/kbd.o $(BUILD)/mmap.o $(BUILD)/pmm.o $(BUILD)/paging.o \
               $(BUILD)/user_probe.o $(BUILD)/user_ctx.o $(BUILD)/ramdisk.o \
               $(BUILD)/syscall.o $(BUILD)/loader.o $(BUILD)/gshsvc.o \
               $(BUILD)/ns.o $(BUILD)/shell.o

STAGE2_SECTORS := 8
KERNEL_SECTORS := 160
KERNEL_LBA := 9
RAMDISK_LBA := 169
RAMDISK_MAX_BYTES := 262144
SPLASH_LBA := 700
SPLASH_SECTORS := 8
SPLASH_DATA_LBA := 708
SPLASH_DATA_SECTORS := 48
SPLASH_DATA_MAX := 24576

USER_CFLAGS := $(CC_TARGET) -march=i386 -std=gnu11 -ffreestanding -fno-pie -fno-pic \
               -fno-stack-protector -fno-asynchronous-unwind-tables -fno-unwind-tables \
               -fno-builtin -fno-common -Wall -Wextra -Werror -Os
USER_LDFLAGS := -m elf_i386 -nostdlib --build-id=none -z noexecstack

CSDK         := $(abspath $(ROOT)/../c_sdk)
SDK_INC      := $(ROOT)/sdk/include
SDK_CFLAGS   := $(USER_CFLAGS) -I$(SDK_INC)
SDK_LIB_OBJS := $(BUILD)/sdk_crt0.o $(BUILD)/sdk_syscall.o $(BUILD)/sdk_gbunix.o \
                $(BUILD)/sdk_string.o $(BUILD)/sdk_stdio.o $(BUILD)/sdk_unistd.o \
                $(BUILD)/sdk_process.o

# Unchanged C SDK sources. chello lives under examples/; sdcc/chello.c is absent.
CSDK_CHELLO  := $(CSDK)/examples/chello.c
CSDK_ECHO    := $(CSDK)/sdcc/echo.c
CSDK_CAT     := $(CSDK)/sdcc/cat.c
CSDK_GSH     := $(CSDK)/sdcc/gsh.c

.PHONY: all image kernel boot stage2 splash ramdisk user sdk check-toolchain test smoke memory userprobe userreturn userctx userident userfd ramdisk-test syscall-test loader-test sdkapps-test spawn-test gsh-test splash-test dirs-test clean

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

$(BUILD)/splash.o: $(ROOT)/boot/splash.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/splash.elf: $(BUILD)/splash.o $(ROOT)/boot/splash.ld
	$(LD) $(LDFLAGS) -T $(ROOT)/boot/splash.ld -o $@ $<

$(BUILD)/splash.bin: $(BUILD)/splash.elf
	$(OBJCOPY) -O binary $< $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert 0<n<=$(SPLASH_SECTORS)*512, f'splash {n} exceeds $(SPLASH_SECTORS)-sector window'"
	@python3 -c "import pathlib; p=pathlib.Path('$@'); b=p.read_bytes(); p.write_bytes(b + bytes($(SPLASH_SECTORS)*512 - len(b)))"

$(BUILD)/splash.dat: $(ROOT)/tools/mksplash.py $(ROOT)/assets/tanux-logo.png | $(BUILD)
	python3 $(ROOT)/tools/mksplash.py --logo $(ROOT)/assets/tanux-logo.png --out $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert 0<n<=$(SPLASH_DATA_MAX), f'splash data {n} exceeds $(SPLASH_DATA_MAX) bytes'; assert n%512==0, 'splash data is not sector-aligned'; assert n<=$(SPLASH_DATA_SECTORS)*512, 'splash data exceeds reserved LBA window'"
	@python3 -c "import pathlib; p=pathlib.Path('$@'); b=p.read_bytes(); p.write_bytes(b + bytes($(SPLASH_DATA_SECTORS)*512 - len(b)))"

$(BUILD)/entry.o: $(ROOT)/kernel/entry.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/isr.o: $(ROOT)/kernel/isr.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/user_probe_asm.o: $(ROOT)/kernel/user_probe.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/%.o: $(ROOT)/kernel/%.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(CFLAGS) -c $< -o $@

# Keep the P2f demo object compact; the kernel load window is now 160 sectors.
$(BUILD)/user_ctx.o: $(ROOT)/kernel/user_ctx.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/syscall.o: $(ROOT)/kernel/syscall.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/loader.o: $(ROOT)/kernel/loader.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/gshsvc.o: $(ROOT)/kernel/gshsvc.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/ns.o: $(ROOT)/kernel/ns.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/user_crt0.o: $(ROOT)/user/crt0.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/hello.o: $(ROOT)/user/hello.c | $(BUILD)
	$(CC) $(USER_CFLAGS) -c $< -o $@

$(BUILD)/fault.o: $(ROOT)/user/fault.c | $(BUILD)
	$(CC) $(USER_CFLAGS) -c $< -o $@

$(BUILD)/hello.elf: $(BUILD)/user_crt0.o $(BUILD)/hello.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(BUILD)/user_crt0.o $(BUILD)/hello.o

$(BUILD)/fault.elf: $(BUILD)/user_crt0.o $(BUILD)/fault.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(BUILD)/user_crt0.o $(BUILD)/fault.o

$(BUILD)/hello.bin: $(BUILD)/hello.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/fault.bin: $(BUILD)/fault.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/sdk_crt0.o: $(ROOT)/sdk/crt0.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/sdk_syscall.o: $(ROOT)/sdk/lib/syscall.c $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_gbunix.o: $(ROOT)/sdk/lib/gbunix.c $(SDK_INC)/gbunix.h $(SDK_INC)/unistd.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_string.o: $(ROOT)/sdk/lib/string.c $(SDK_INC)/string.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_stdio.o: $(ROOT)/sdk/lib/stdio.c $(SDK_INC)/stdio.h $(SDK_INC)/gbunix.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_unistd.o: $(ROOT)/sdk/lib/unistd.c $(SDK_INC)/unistd.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_process.o: $(ROOT)/sdk/lib/process.c $(SDK_INC)/process.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

# Copy unchanged app sources so quoted includes resolve against x86/sdk/include
# shims instead of the SM83 headers sitting beside the original .c files.
$(BUILD)/apps/chello.c: $(CSDK_CHELLO) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_CHELLO) $@

$(BUILD)/apps/echo.c: $(CSDK_ECHO) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_ECHO) $@

$(BUILD)/apps/cat.c: $(CSDK_CAT) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_CAT) $@

$(BUILD)/apps/gsh.c: $(CSDK_GSH) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_GSH) $@

$(BUILD)/chello.o: $(BUILD)/apps/chello.c $(SDK_INC)/stdio.h
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/echo.o: $(BUILD)/apps/echo.c $(SDK_INC)/gbunix.h $(SDK_INC)/stdio.h $(SDK_INC)/shell_args.h
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/cat.o: $(BUILD)/apps/cat.c $(SDK_INC)/unistd.h $(SDK_INC)/shell_args.h $(SDK_INC)/streams.h $(SDK_INC)/gbunix.h
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/gsh.o: $(BUILD)/apps/gsh.c $(SDK_INC)/gbunix.h $(SDK_INC)/process.h $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h $(SDK_INC)/string.h $(SDK_INC)/shell_path.h
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/chello.elf: $(SDK_LIB_OBJS) $(BUILD)/chello.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/chello.o

$(BUILD)/echo.elf: $(SDK_LIB_OBJS) $(BUILD)/echo.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/echo.o

$(BUILD)/cat.elf: $(SDK_LIB_OBJS) $(BUILD)/cat.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/cat.o

$(BUILD)/gsh.elf: $(SDK_LIB_OBJS) $(BUILD)/gsh.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/gsh.o

$(BUILD)/chello.bin: $(BUILD)/chello.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/echo.bin: $(BUILD)/echo.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/cat.bin: $(BUILD)/cat.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/gsh.bin: $(BUILD)/gsh.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/spawn.o: $(ROOT)/user/spawn.c $(SDK_INC)/process.h $(SDK_INC)/stdio.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/nest.o: $(ROOT)/user/nest.c $(SDK_INC)/process.h $(SDK_INC)/stdio.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/orphan.o: $(ROOT)/user/orphan.c $(SDK_INC)/process.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/spawn.elf: $(SDK_LIB_OBJS) $(BUILD)/spawn.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/spawn.o

$(BUILD)/nest.elf: $(SDK_LIB_OBJS) $(BUILD)/nest.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/nest.o

$(BUILD)/orphan.elf: $(SDK_LIB_OBJS) $(BUILD)/orphan.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/orphan.o

$(BUILD)/spawn.bin: $(BUILD)/spawn.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/nest.bin: $(BUILD)/nest.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/orphan.bin: $(BUILD)/orphan.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/kernel.elf: $(KERNEL_OBJS) $(ROOT)/kernel/linker.ld
	$(LD) $(LDFLAGS) -T $(ROOT)/kernel/linker.ld -o $@ $(KERNEL_OBJS)
	@$(READELF) -h $@ | grep -q 'Class:.*ELF32' || { echo "kernel is not ELF32"; exit 1; }
	@$(READELF) -h $@ | grep -q 'Machine:.*Intel 80386' || { echo "kernel is not i386"; exit 1; }

$(BUILD)/kernel.bin: $(BUILD)/kernel.elf
	$(OBJCOPY) -O binary $< $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert n<=$(KERNEL_SECTORS)*512, f'kernel {n} exceeds $(KERNEL_SECTORS)-sector load window'"

$(BUILD)/rootfs/hello: $(ROOT)/tools/packgbx.py $(BUILD)/hello.elf $(BUILD)/hello.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/hello.elf --bin $(BUILD)/hello.bin --out $@

$(BUILD)/rootfs/fault: $(ROOT)/tools/packgbx.py $(BUILD)/fault.elf $(BUILD)/fault.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/fault.elf --bin $(BUILD)/fault.bin --out $@

$(BUILD)/rootfs/chello: $(ROOT)/tools/packgbx.py $(BUILD)/chello.elf $(BUILD)/chello.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/chello.elf --bin $(BUILD)/chello.bin --out $@

$(BUILD)/rootfs/echo: $(ROOT)/tools/packgbx.py $(BUILD)/echo.elf $(BUILD)/echo.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/echo.elf --bin $(BUILD)/echo.bin --out $@

$(BUILD)/rootfs/cat: $(ROOT)/tools/packgbx.py $(BUILD)/cat.elf $(BUILD)/cat.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/cat.elf --bin $(BUILD)/cat.bin --out $@

$(BUILD)/rootfs/gsh: $(ROOT)/tools/packgbx.py $(BUILD)/gsh.elf $(BUILD)/gsh.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/gsh.elf --bin $(BUILD)/gsh.bin --out $@

$(BUILD)/rootfs/spawn: $(ROOT)/tools/packgbx.py $(BUILD)/spawn.elf $(BUILD)/spawn.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/spawn.elf --bin $(BUILD)/spawn.bin --out $@

$(BUILD)/rootfs/nest: $(ROOT)/tools/packgbx.py $(BUILD)/nest.elf $(BUILD)/nest.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/nest.elf --bin $(BUILD)/nest.bin --out $@

$(BUILD)/rootfs/orphan: $(ROOT)/tools/packgbx.py $(BUILD)/orphan.elf $(BUILD)/orphan.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/orphan.elf --bin $(BUILD)/orphan.bin --out $@

$(BUILD)/ramdisk.img: $(ROOT)/tools/mkramdisk.py $(ROOT)/tools/packgbx.py \
		$(ROOT)/rootfs/README.TXT $(ROOT)/rootfs/motd.txt \
		$(BUILD)/rootfs/hello $(BUILD)/rootfs/fault \
		$(BUILD)/rootfs/chello $(BUILD)/rootfs/echo $(BUILD)/rootfs/cat \
		$(BUILD)/rootfs/spawn $(BUILD)/rootfs/nest $(BUILD)/rootfs/orphan \
		$(BUILD)/rootfs/gsh | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	cp $(ROOT)/rootfs/README.TXT $(ROOT)/rootfs/motd.txt $(BUILD)/rootfs/
	python3 $(ROOT)/tools/packgbx.py --fixture badhdr --out $(BUILD)/rootfs/badhdr
	python3 $(ROOT)/tools/packgbx.py --fixture sm83gbx --out $(BUILD)/rootfs/sm83gbx
	python3 $(ROOT)/tools/packgbx.py --fixture badarch --out $(BUILD)/rootfs/badarch
	python3 $(ROOT)/tools/packgbx.py --fixture toobig --out $(BUILD)/rootfs/toobig
	python3 $(ROOT)/tools/mkramdisk.py --rootfs $(BUILD)/rootfs --out $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert 0<n<=$(RAMDISK_MAX_BYTES), f'ramdisk {n} exceeds $(RAMDISK_MAX_BYTES) bytes'; assert n%512==0, 'ramdisk is not sector-aligned'"

image: check-toolchain $(BUILD)/boot.bin $(BUILD)/stage2.bin $(BUILD)/kernel.bin $(BUILD)/ramdisk.img $(BUILD)/splash.bin $(BUILD)/splash.dat
	python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); p.write_bytes(bytes(512*2880))"
	dd if=$(BUILD)/boot.bin of=$(BUILD)/gbunix.img conv=notrunc status=none
	dd if=$(BUILD)/stage2.bin of=$(BUILD)/gbunix.img seek=1 conv=notrunc status=none
	dd if=$(BUILD)/kernel.bin of=$(BUILD)/gbunix.img seek=$(KERNEL_LBA) conv=notrunc status=none
	dd if=$(BUILD)/ramdisk.img of=$(BUILD)/gbunix.img seek=$(RAMDISK_LBA) conv=notrunc status=none
	dd if=$(BUILD)/splash.bin of=$(BUILD)/gbunix.img seek=$(SPLASH_LBA) conv=notrunc status=none
	dd if=$(BUILD)/splash.dat of=$(BUILD)/gbunix.img seek=$(SPLASH_DATA_LBA) conv=notrunc status=none
	@python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); b=p.read_bytes(); assert len(b)==512*2880; assert b[510]==0x55 and b[511]==0xAA; k=pathlib.Path('$(BUILD)/kernel.bin').read_bytes(); s=pathlib.Path('$(BUILD)/stage2.bin').read_bytes(); r=pathlib.Path('$(BUILD)/ramdisk.img').read_bytes(); sp=pathlib.Path('$(BUILD)/splash.bin').read_bytes(); sd=pathlib.Path('$(BUILD)/splash.dat').read_bytes(); assert b[512:512+len(s)]==s; assert b[$(KERNEL_LBA)*512:$(KERNEL_LBA)*512+len(k)]==k; assert b[$(RAMDISK_LBA)*512:$(RAMDISK_LBA)*512+len(r)]==r; assert b[$(SPLASH_LBA)*512:$(SPLASH_LBA)*512+len(sp)]==sp; assert b[$(SPLASH_DATA_LBA)*512:$(SPLASH_DATA_LBA)*512+len(sd)]==sd; assert $(KERNEL_LBA)==1+$(STAGE2_SECTORS); assert $(RAMDISK_LBA)==$(KERNEL_LBA)+$(KERNEL_SECTORS); assert $(SPLASH_DATA_LBA)==$(SPLASH_LBA)+$(SPLASH_SECTORS); assert $(STAGE2_SECTORS)<=8; assert $(KERNEL_SECTORS)<=160; assert len(s)==$(STAGE2_SECTORS)*512; assert len(sp)==$(SPLASH_SECTORS)*512; assert len(sd)==$(SPLASH_DATA_SECTORS)*512; assert $(RAMDISK_LBA)+($(RAMDISK_MAX_BYTES)//512)<=$(SPLASH_LBA)"
	@echo "built $(BUILD)/gbunix.img"

boot: $(BUILD)/boot.bin
stage2: $(BUILD)/stage2.bin
splash: $(BUILD)/splash.bin $(BUILD)/splash.dat
kernel: $(BUILD)/kernel.elf $(BUILD)/kernel.bin
ramdisk: $(BUILD)/ramdisk.img
user: $(BUILD)/rootfs/hello $(BUILD)/rootfs/fault
sdk: $(BUILD)/rootfs/chello $(BUILD)/rootfs/echo $(BUILD)/rootfs/cat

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

ramdisk-test: image
	sh $(ROOT)/tests/ramdisk.sh

syscall-test: image
	sh $(ROOT)/tests/syscall.sh

loader-test: image
	sh $(ROOT)/tests/loader.sh

sdkapps-test: image
	sh $(ROOT)/tests/sdkapps.sh

spawn-test: image
	sh $(ROOT)/tests/spawn.sh

gsh-test: image
	sh $(ROOT)/tests/gsh.sh

splash-test: image
	sh $(ROOT)/tests/splash.sh

dirs-test: image
	sh $(ROOT)/tests/dirs.sh

test: smoke memory userprobe userreturn userctx userident userfd ramdisk-test syscall-test loader-test sdkapps-test spawn-test gsh-test splash-test dirs-test

clean:
	rm -rf $(BUILD)
