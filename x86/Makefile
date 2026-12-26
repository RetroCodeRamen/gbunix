# TanuX PC P0/P1/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f — confined to x86/. No host libc, no physical disks.

ROOT     := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
BUILD    := $(ROOT)/build
# Public version and PC milestone (contract C-027f P6): one source each,
# read without git so builds stay deterministic.
VERSION_FILE    := $(ROOT)/../VERSION
MILESTONE_FILE  := $(ROOT)/MILESTONE
TANUX_VERSION   := $(strip $(shell cat $(VERSION_FILE)))
TANUX_MILESTONE := $(strip $(shell cat $(MILESTONE_FILE)))
ifeq ($(origin CC),default)
CC       := $(shell $(ROOT)/tools/select-cc.sh)
endif
CC       ?= $(shell $(ROOT)/tools/select-cc.sh)
AS       ?= as
LD       ?= ld
OBJCOPY  ?= objcopy
READELF  ?= readelf

# The kernel uses no SSE, so 4-byte stack alignment is enough. The default
# of 16 pads every call and costs kilobytes of the kernel load window.
ifeq ($(CC),clang)
CC_TARGET := -target i386-unknown-none-elf
CC_STACK  := -mstack-alignment=4
else
CC_TARGET := -m32
CC_STACK  := -mpreferred-stack-boundary=2
endif

CFLAGS   := $(CC_TARGET) $(CC_STACK) -march=i386 -std=gnu11 -ffreestanding -fno-pie -fno-pic \
            -fno-stack-protector -fno-asynchronous-unwind-tables -fno-unwind-tables \
            -fno-builtin -fno-common -Wall -Wextra -Werror -Os -I$(ROOT)/kernel
ASFLAGS  := --32
LDFLAGS  := -m elf_i386 -nostdlib --build-id=none -z noexecstack

KERNEL_HDRS := $(ROOT)/kernel/io.h $(ROOT)/kernel/serial.h $(ROOT)/kernel/vga.h \
               $(ROOT)/kernel/cpu.h $(ROOT)/kernel/gdt.h $(ROOT)/kernel/idt.h \
               $(ROOT)/kernel/pic.h $(ROOT)/kernel/pit.h $(ROOT)/kernel/kbd.h \
               $(ROOT)/kernel/mmap.h $(ROOT)/kernel/pmm.h $(ROOT)/kernel/paging.h \
               $(ROOT)/kernel/user_probe.h $(ROOT)/kernel/user_ctx.h \
               $(ROOT)/kernel/ramdisk.h $(ROOT)/kernel/syscall.h \
               $(ROOT)/kernel/loader.h $(ROOT)/kernel/gshsvc.h \
               $(ROOT)/kernel/ns.h $(ROOT)/kernel/shell.h \
               $(ROOT)/kernel/term.h $(ROOT)/kernel/overlay.h \
               $(ROOT)/kernel/power.h $(ROOT)/kernel/sched.h \
               $(ROOT)/kernel/display.h $(ROOT)/kernel/input.h \
               $(ROOT)/kernel/store.h $(ROOT)/kernel/palette.h \
               $(ROOT)/kernel/canvas.h $(ROOT)/kernel/gfxdrv.h \
               $(ROOT)/kernel/mouse.h $(ROOT)/kernel/event.h \
               $(ROOT)/kernel/fdc.h $(ROOT)/kernel/save.h \
               $(ROOT)/kernel/pipe.h

KERNEL_OBJS := $(BUILD)/entry.o $(BUILD)/isr.o $(BUILD)/user_probe_asm.o \
               $(BUILD)/kmain.o $(BUILD)/vga.o $(BUILD)/serial.o $(BUILD)/kstring.o \
               $(BUILD)/gdt.o $(BUILD)/idt.o $(BUILD)/pic.o $(BUILD)/pit.o \
               $(BUILD)/kbd.o $(BUILD)/mmap.o $(BUILD)/pmm.o $(BUILD)/paging.o \
               $(BUILD)/user_probe.o $(BUILD)/user_ctx.o $(BUILD)/ramdisk.o \
               $(BUILD)/syscall.o $(BUILD)/loader.o $(BUILD)/gshsvc.o \
               $(BUILD)/ns.o $(BUILD)/shell.o $(BUILD)/term.o \
               $(BUILD)/overlay.o $(BUILD)/power.o $(BUILD)/power_rm.o \
               $(BUILD)/sched.o $(BUILD)/sched_switch.o $(BUILD)/display.o \
               $(BUILD)/input.o $(BUILD)/store.o \
               $(BUILD)/canvas.o $(BUILD)/vga12.o \
               $(BUILD)/mouse.o $(BUILD)/event.o \
               $(BUILD)/fdc.o $(BUILD)/save.o $(BUILD)/pipe.o

STAGE2_SECTORS := 8
KERNEL_SECTORS := 176
KERNEL_LBA := 9
RAMDISK_LBA := 185
RAMDISK_MAX_BYTES := 327680
SPLASH_LBA := 828
SPLASH_SECTORS := 8
SPLASH_DATA_LBA := 836
SPLASH_DATA_SECTORS := 48
SPLASH_DATA_MAX := 24576

USER_CFLAGS := $(CC_TARGET) -march=i386 -std=gnu11 -ffreestanding -fno-pie -fno-pic \
               -fno-stack-protector -fno-asynchronous-unwind-tables -fno-unwind-tables \
               -fno-builtin -fno-common -Wall -Wextra -Werror -Os \
               -ffunction-sections -fdata-sections
# Drop unused SDK functions so FILE stdio stays inside the 320 KiB
# ramdisk window that ends where VGA scrollback starts at 0x00090000.
USER_LDFLAGS := -m elf_i386 -nostdlib --build-id=none -z noexecstack --gc-sections

CSDK         := $(abspath $(ROOT)/../c_sdk)
SDK_INC      := $(ROOT)/sdk/include
SDK_CFLAGS   := $(USER_CFLAGS) -I$(SDK_INC)
# Unchanged c_sdk application sources compile with the same SDK flags.
# GCC reports -Wparentheses for assignment-in-condition loops such as
# gsh.c parse_pid (`while(c=*s++)`). Keep that warning visible on copied
# shared apps; do not fail those objects on it. filecopy.c also needs
# -Wno-error=sign-compare; see the filecopy.o rule. CSDK_CLI objects
# use CSDK_CLI_CFLAGS for the same mixed int/unsigned compares in
# unchanged head.c, tail.c, wc.c and cmp.c, for unused argc/argv
# in unchanged true.c and false.c, and for misleading indentation
# in unchanged strings.c (`if(n==4) putchar(10); close(fd);`).
# Kernel, x86/sdk, and PC-only user objects keep fatal -Werror,
# including -Wparentheses and -Wmisleading-indentation.
CSDK_APP_CFLAGS := $(SDK_CFLAGS) -Wno-error=parentheses
CSDK_CLI_CFLAGS := $(CSDK_APP_CFLAGS) -Wno-error=sign-compare -Wno-error=unused-parameter -Wno-error=misleading-indentation
# Shared GBUI modules in c_sdk/sdcc/lib. Files uses the file picker
# (file_picker); ui_pick has no packed user yet.
GBUI_LIB := ui_controls ui_session ui_notice gbui_window gbui_menu gbui_dialog \
            gbui_prompt gbui_text gbui_type gbui_picker file_picker ui_pick
GBUI_HDRS := $(SDK_INC)/gbui.h $(SDK_INC)/ui.h $(SDK_INC)/gfx.h \
             $(SDK_INC)/input.h $(SDK_INC)/gbunix.h
SDK_LIB_OBJS := $(BUILD)/sdk_crt0.o $(BUILD)/sdk_syscall.o $(BUILD)/sdk_gbunix.o \
                $(BUILD)/sdk_string.o $(BUILD)/sdk_stdio.o $(BUILD)/sdk_unistd.o \
                $(BUILD)/sdk_process.o $(BUILD)/sdk_memory.o \
                $(GBUI_LIB:%=$(BUILD)/sdk_%.o) $(BUILD)/sdk_gfx.o \
                $(BUILD)/sdk_gfx_ui.o $(BUILD)/sdk_gfx_bitmap.o $(BUILD)/sdk_event.o \
                $(BUILD)/sdk_power.o $(BUILD)/sdk_display.o $(BUILD)/sdk_input.o \
                $(BUILD)/sdk_store.o \
                $(BUILD)/sdk_stdlib.o \
                $(BUILD)/sdk_ctype.o

# Portable Game Boy command-line programs. After a chain sync, add one
# name to CSDK_CLI and one CSDK_CLI_SRC_<name> path. The generic rules
# below copy, compile, link and pack each unchanged c_sdk source.
CSDK_CLI := grep head tail wc uniq cmp sum strings basename dirname true false sdwc sdcmp sduniq sdargs sdcp sdfmt sddata fmtdemo readline sdstream streamdemo
CSDK_CLI_SRC_grep := $(CSDK)/ports/grep.c
CSDK_CLI_SRC_head := $(CSDK)/ports/head.c
CSDK_CLI_SRC_tail := $(CSDK)/ports/tail.c
CSDK_CLI_SRC_wc := $(CSDK)/ports/wc.c
CSDK_CLI_SRC_uniq := $(CSDK)/ports/uniq.c
CSDK_CLI_SRC_cmp := $(CSDK)/ports/cmp.c
CSDK_CLI_SRC_sum := $(CSDK)/sdcc/ports/sum.c
CSDK_CLI_SRC_strings := $(CSDK)/ports/strings.c
CSDK_CLI_SRC_basename := $(CSDK)/ports/basename.c
CSDK_CLI_SRC_dirname := $(CSDK)/ports/dirname.c
CSDK_CLI_SRC_true := $(CSDK)/ports/true.c
CSDK_CLI_SRC_false := $(CSDK)/ports/false.c
CSDK_CLI_SRC_sdwc := $(CSDK)/ports/wc.c
CSDK_CLI_SRC_sdcmp := $(CSDK)/ports/cmp.c
CSDK_CLI_SRC_sduniq := $(CSDK)/ports/uniq.c
CSDK_CLI_SRC_sdargs := $(CSDK)/sdcc/args.c
CSDK_CLI_SRC_sdcp := $(CSDK)/sdcc/copy.c
CSDK_CLI_SRC_sdfmt := $(CSDK)/sdcc/formattest.c
CSDK_CLI_SRC_sddata := $(CSDK)/sdcc/initialized.c
CSDK_CLI_SRC_fmtdemo := $(CSDK)/examples/fmtdemo.c
CSDK_CLI_SRC_readline := $(CSDK)/examples/readline.c
CSDK_CLI_SRC_sdstream := $(CSDK)/sdcc/streamtest.c
CSDK_CLI_SRC_streamdemo := $(CSDK)/examples/streamdemo.c
# Graphics programs. The generic rules serve them too.
CSDK_CLI += guidemo desk paint notes notesmenu files fileview fileops
CSDK_CLI_SRC_guidemo := $(CSDK)/sdcc/guidemo.c
CSDK_CLI_SRC_desk := $(CSDK)/sdcc/desk.c
CSDK_CLI_SRC_paint := $(CSDK)/sdcc/paint.c
CSDK_CLI_SRC_notes := $(CSDK)/sdcc/notes.c
CSDK_CLI_SRC_notesmenu := $(CSDK)/sdcc/notesmenu.c
CSDK_CLI_SRC_files := $(CSDK)/sdcc/files.c
CSDK_CLI_SRC_fileview := $(CSDK)/sdcc/fileview.c
CSDK_CLI_SRC_fileops := $(CSDK)/sdcc/fileops.c
# Endless background workload for jobs and gbtop (Game Boy name).
CSDK_CLI += topworker
CSDK_CLI_SRC_topworker := $(CSDK)/sdcc/gbtop_worker.c
CSDK_CLI_ROOTFS := $(addprefix $(BUILD)/rootfs/,$(CSDK_CLI))

# Sources that build unchanged but would fail at run time until their
# c_sdk open flags change (docs/PARITY-NOTES.md). abi-test compiles and
# links them; they are not packed. To pack one, move it to CSDK_CLI.
CSDK_WAIT := cfile cblock
CSDK_CLI_SRC_cfile := $(CSDK)/examples/cfile.c
CSDK_CLI_SRC_cblock := $(CSDK)/examples/cblock.c
CSDK_WAIT_ELFS := $(patsubst %,$(BUILD)/%.elf,$(CSDK_WAIT))
# cblock.c compares a plain char with i&255. char is unsigned on the
# Game Boy and signed in i386 GCC.
$(BUILD)/cblock.o: CSDK_CLI_CFLAGS += -funsigned-char

# Unchanged C SDK sources. chello lives under examples/; sdcc/chello.c is absent.
CSDK_CHELLO  := $(CSDK)/examples/chello.c
CSDK_ECHO    := $(CSDK)/sdcc/echo.c
CSDK_CAT     := $(CSDK)/sdcc/cat.c
CSDK_GSH     := $(CSDK)/sdcc/gsh.c
CSDK_GBTOP   := $(CSDK)/sdcc/gbtop.c
CSDK_LS      := $(CSDK)/sdcc/ls.c
CSDK_PWD     := $(CSDK)/sdcc/pwd.c
CSDK_SORT    := $(CSDK)/sdcc/sort.c
CSDK_ARGS    := $(CSDK)/sdcc/args.c
CSDK_SDHELLO := $(CSDK)/sdcc/hello.c
CSDK_TERMDEMO := $(CSDK)/sdcc/termdemo.c
CSDK_FORMATTEST := $(CSDK)/sdcc/formattest.c
CSDK_EDIT    := $(CSDK)/sdcc/edit.c
CSDK_COPY    := $(CSDK)/sdcc/copy.c
CSDK_FILECOPY := $(CSDK)/sdcc/filecopy.c
CSDK_SH      := $(CSDK)/sdcc/sh.c
CSDK_PROCDEMO := $(CSDK)/sdcc/procdemo.c
CSDK_PROCROOT := $(CSDK)/sdcc/proc_root.c
CSDK_PROCPEER := $(CSDK)/sdcc/proc_peer.c

# TanuX writes to its boot floppy. The tests get a QEMU that throws those
# writes away, so they all start from the same image and the built image stays
# as built. Only persist.sh, on its own copies, uses the real one.
QEMU_REAL := $(or $(QEMU),qemu-system-i386)
QEMU_SNAPSHOT := $(BUILD)/qemu-snapshot
override QEMU := $(QEMU_SNAPSHOT)
export QEMU QEMU_REAL

.PHONY: persist-test all image kernel boot stage2 splash ramdisk user sdk check-toolchain test smoke memory userprobe userreturn userctx userident userfd ramdisk-test syscall-test loader-test sdkapps-test spawn-test gsh-test splash-test dirs-test textapps-test writefs-test power-test scrollback-test pager-test manual-test sched-test jobs-test pipes-test keys-test cli-test etc-test display-test input-test store-test console-test palette-test canvas-test mouse-test gbui-test desk-test files-test paint-test abi-test hwtest-test clean

all: image

$(BUILD):
	mkdir -p $(BUILD)

$(QEMU_SNAPSHOT): $(ROOT)/Makefile | $(BUILD)
	printf '#!/bin/sh\nTMPDIR="%s" exec "%s" -snapshot "$$@"\n' '$(BUILD)' '$(QEMU_REAL)' > $@
	chmod +x $@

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

# One shared logo source (C-043, GUI-GUIDE rule 5); palette from the PC
# token table in kernel/palette.h.
SPLASH_LOGO := $(abspath $(ROOT)/../docs/assets/tanux-logo.png)
SPLASH_TOKENS := $(ROOT)/kernel/palette.h

$(BUILD)/splash.dat: $(ROOT)/tools/mksplash.py $(SPLASH_LOGO) $(SPLASH_TOKENS) | $(BUILD)
	python3 $(ROOT)/tools/mksplash.py --logo $(SPLASH_LOGO) --tokens $(SPLASH_TOKENS) --out $@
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

$(BUILD)/shell.o: $(ROOT)/kernel/shell.c $(KERNEL_HDRS) $(VERSION_FILE) $(MILESTONE_FILE) | $(BUILD)
	@test -n "$(TANUX_VERSION)" && test -n "$(TANUX_MILESTONE)" || { echo "VERSION or x86/MILESTONE empty"; exit 1; }
	$(CC) $(CFLAGS) -DTANUX_VERSION='"$(TANUX_VERSION)"' -DTANUX_MILESTONE='"$(TANUX_MILESTONE)"' -c $< -o $@

# The canvas draws text with the Game Boy font, from its one source.
SHARED_FONT := $(abspath $(ROOT)/../kernel/font.py)

$(BUILD)/font8.h: $(ROOT)/tools/mkfont.py $(SHARED_FONT) | $(BUILD)
	python3 $(ROOT)/tools/mkfont.py --font $(dir $(SHARED_FONT)) --out $@

$(BUILD)/canvas.o: $(ROOT)/kernel/canvas.c $(KERNEL_HDRS) $(BUILD)/font8.h | $(BUILD)
	$(CC) $(CFLAGS) -I$(BUILD) -c $< -o $@

# Kernel C files compile with -Os so kernel.bin stays inside the
# KERNEL_SECTORS load window. These rules remain so a later CFLAGS change
# cannot silently grow those objects back to -O2.
$(BUILD)/user_ctx.o: $(ROOT)/kernel/user_ctx.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/syscall.o: $(ROOT)/kernel/syscall.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/loader.o: $(ROOT)/kernel/loader.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/gshsvc.o: $(ROOT)/kernel/gshsvc.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/ns.o: $(ROOT)/kernel/ns.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/term.o: $(ROOT)/kernel/term.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/overlay.o: $(ROOT)/kernel/overlay.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/power.o: $(ROOT)/kernel/power.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/sched.o: $(ROOT)/kernel/sched.c $(KERNEL_HDRS) | $(BUILD)
	$(CC) $(filter-out -O2 -Os,$(CFLAGS)) -Os -c $< -o $@

$(BUILD)/power_rm.o: $(ROOT)/kernel/power_rm.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

$(BUILD)/sched_switch.o: $(ROOT)/kernel/sched_switch.S | $(BUILD)
	$(AS) $(ASFLAGS) -o $@ $<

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

$(BUILD)/sdk_stdlib.o: $(ROOT)/sdk/lib/stdlib.c $(SDK_INC)/stdlib.h $(SDK_INC)/unistd.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_ctype.o: $(ROOT)/sdk/lib/ctype.c $(SDK_INC)/ctype.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_stdio.o: $(ROOT)/sdk/lib/stdio.c $(SDK_INC)/stdio.h $(SDK_INC)/gbunix.h $(SDK_INC)/unistd.h $(SDK_INC)/fcntl.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_unistd.o: $(ROOT)/sdk/lib/unistd.c $(SDK_INC)/unistd.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_process.o: $(ROOT)/sdk/lib/process.c $(SDK_INC)/process.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_memory.o: $(ROOT)/sdk/lib/memory.c $(SDK_INC)/memory.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_gfx.o: $(ROOT)/sdk/lib/gfx.c $(SDK_INC)/gfx.h $(SDK_INC)/gbunix.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

# The graphics helpers (gfx_load, ui_fill, ui_text, ui_icon, gfx_get,
# gfx_pixel) are the unchanged shared library sources (C-002).
$(BUILD)/apps/gfx_ui.c $(BUILD)/apps/gfx_bitmap.c: $(BUILD)/apps/gfx_%.c: $(CSDK)/sdcc/lib/gfx_%.c | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $< $@

$(BUILD)/sdk_gfx_ui.o $(BUILD)/sdk_gfx_bitmap.o: $(BUILD)/sdk_gfx_%.o: $(BUILD)/apps/gfx_%.c $(SDK_INC)/gfx.h $(SDK_INC)/gbunix.h | $(BUILD)
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/sdk_event.o: $(ROOT)/sdk/lib/event.c $(SDK_INC)/input.h $(SDK_INC)/gbunix.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

# The unchanged shared pointer helper (C-002, C-033) and Desk's pictures. They
# are copied alone, so that mouse.h finds the PC input.h and gfx.h.
SHARED_INC := $(BUILD)/shared

$(SHARED_INC)/mouse.h $(SHARED_INC)/desk_art.h: $(SHARED_INC)/%: $(CSDK)/sdcc/% | $(BUILD)
	mkdir -p $(SHARED_INC)
	cp $< $@

# The GBUI toolkit is the unchanged shared library source (C-002, C-022).
$(GBUI_LIB:%=$(BUILD)/apps/%.c): $(BUILD)/apps/%.c: $(CSDK)/sdcc/lib/%.c | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $< $@

$(GBUI_LIB:%=$(BUILD)/sdk_%.o): $(BUILD)/sdk_%.o: $(BUILD)/apps/%.c $(GBUI_HDRS) $(SHARED_INC)/mouse.h $(SDK_INC)/process.h $(SDK_INC)/string.h $(SDK_INC)/streams.h $(SDK_INC)/unistd.h | $(BUILD)
	$(CC) $(CSDK_APP_CFLAGS) -I$(SHARED_INC) -c $< -o $@

$(BUILD)/sdk_power.o: $(ROOT)/sdk/lib/power.c $(SDK_INC)/tanux_power.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_display.o: $(ROOT)/sdk/lib/display.c $(SDK_INC)/tanux_display.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_input.o: $(ROOT)/sdk/lib/input.c $(SDK_INC)/tanux_input.h $(SDK_INC)/tanux_sys.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/sdk_store.o: $(ROOT)/sdk/lib/store.c $(SDK_INC)/tanux_store.h $(SDK_INC)/tanux_sys.h | $(BUILD)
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

$(BUILD)/apps/gbtop.c: $(CSDK_GBTOP) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_GBTOP) $@

$(BUILD)/apps/ls.c: $(CSDK_LS) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_LS) $@

$(BUILD)/apps/pwd.c: $(CSDK_PWD) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_PWD) $@

$(BUILD)/apps/sort.c: $(CSDK_SORT) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_SORT) $@

$(BUILD)/apps/args.c: $(CSDK_ARGS) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_ARGS) $@

$(BUILD)/apps/sdhello.c: $(CSDK_SDHELLO) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_SDHELLO) $@

$(BUILD)/apps/termdemo.c: $(CSDK_TERMDEMO) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_TERMDEMO) $@

$(BUILD)/apps/formattest.c: $(CSDK_FORMATTEST) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_FORMATTEST) $@

$(BUILD)/apps/edit.c: $(CSDK_EDIT) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_EDIT) $@

$(BUILD)/apps/copy.c: $(CSDK_COPY) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_COPY) $@

$(BUILD)/apps/filecopy.c: $(CSDK_FILECOPY) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_FILECOPY) $@

$(BUILD)/apps/sh.c: $(CSDK_SH) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_SH) $@

$(BUILD)/apps/procdemo.c: $(CSDK_PROCDEMO) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_PROCDEMO) $@

$(BUILD)/apps/proc_root.c: $(CSDK_PROCROOT) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_PROCROOT) $@

$(BUILD)/apps/proc_peer.c: $(CSDK_PROCPEER) | $(BUILD)
	mkdir -p $(BUILD)/apps
	cp $(CSDK_PROCPEER) $@

$(BUILD)/chello.o: $(BUILD)/apps/chello.c $(SDK_INC)/stdio.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/echo.o: $(BUILD)/apps/echo.c $(SDK_INC)/gbunix.h $(SDK_INC)/stdio.h $(SDK_INC)/shell_args.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/cat.o: $(BUILD)/apps/cat.c $(SDK_INC)/unistd.h $(SDK_INC)/shell_args.h $(SDK_INC)/streams.h $(SDK_INC)/gbunix.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

# Unchanged gsh.c parse_pid uses `while(c=*s++)`. SDCC accepts that;
# PC GCC reports -Wparentheses. CSDK_APP_CFLAGS keeps the warning
# visible without failing this object.
$(BUILD)/gsh.o: $(BUILD)/apps/gsh.c $(SDK_INC)/gbunix.h $(SDK_INC)/process.h $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h $(SDK_INC)/string.h $(SDK_INC)/shell_path.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

# Unchanged gbtop.c is written for SDCC. GCC -Werror reports
# -Wparentheses at the owner-row expression and -Wsign-compare on
# proc_info epoch. Keep the source untouched and silence those two
# warnings for this translation unit only.
$(BUILD)/gbtop.o: $(BUILD)/apps/gbtop.c $(SDK_INC)/gbunix.h $(SDK_INC)/gfx.h $(SDK_INC)/process.h $(SDK_INC)/memory.h
	$(CC) $(SDK_CFLAGS) -Wno-parentheses -Wno-sign-compare -c $< -o $@

$(BUILD)/ls.o: $(BUILD)/apps/ls.c $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h $(SDK_INC)/streams.h $(SDK_INC)/shell_args.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/pwd.o: $(BUILD)/apps/pwd.c $(SDK_INC)/gbunix.h $(SDK_INC)/streams.h $(SDK_INC)/stdio.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/sort.o: $(BUILD)/apps/sort.c $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h $(SDK_INC)/string.h $(SDK_INC)/shell_args.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/args.o: $(BUILD)/apps/args.c $(SDK_INC)/stdio.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/sdhello.o: $(BUILD)/apps/sdhello.c $(SDK_INC)/gbunix.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/termdemo.o: $(BUILD)/apps/termdemo.c $(SDK_INC)/curses.h $(SDK_INC)/gbunix.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/formattest.o: $(BUILD)/apps/formattest.c $(SDK_INC)/stdio.h $(SDK_INC)/string.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/edit.o: $(BUILD)/apps/edit.c $(SDK_INC)/curses.h $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/copy.o: $(BUILD)/apps/copy.c $(SDK_INC)/stdio.h $(SDK_INC)/unistd.h $(SDK_INC)/string.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

# Unchanged filecopy.c compares int n with unsigned 65520u-total.
# Keep that warning visible; do not fail this object on it.
$(BUILD)/filecopy.o: $(BUILD)/apps/filecopy.c $(GBUI_HDRS) $(SDK_INC)/shell_args.h $(SDK_INC)/process.h $(SDK_INC)/unistd.h $(SDK_INC)/string.h
	$(CC) $(CSDK_APP_CFLAGS) -Wno-error=sign-compare -c $< -o $@

$(BUILD)/sh.o: $(BUILD)/apps/sh.c $(SDK_INC)/gbunix.h $(SDK_INC)/process.h $(SDK_INC)/streams.h $(SDK_INC)/shell_args.h $(SDK_INC)/shell_path.h $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h $(SDK_INC)/string.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/procdemo.o: $(BUILD)/apps/procdemo.c $(SDK_INC)/stdio.h $(SDK_INC)/process.h $(SDK_INC)/shell_args.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/proc_root.o: $(BUILD)/apps/proc_root.c $(SDK_INC)/stdio.h $(SDK_INC)/process.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/proc_peer.o: $(BUILD)/apps/proc_peer.c $(SDK_INC)/stdio.h $(SDK_INC)/process.h
	$(CC) $(CSDK_APP_CFLAGS) -c $< -o $@

$(BUILD)/jobloop.o: $(ROOT)/user/jobloop.c $(SDK_INC)/process.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/ovfill.o: $(ROOT)/user/ovfill.c $(SDK_INC)/unistd.h $(SDK_INC)/stdio.h $(SDK_INC)/string.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/reboot.o: $(ROOT)/user/reboot.c $(SDK_INC)/tanux_power.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/screen.o: $(ROOT)/user/screen.c $(SDK_INC)/tanux_display.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/inputprog.o: $(ROOT)/user/input.c $(SDK_INC)/tanux_input.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/storeprog.o: $(ROOT)/user/store.c $(SDK_INC)/tanux_store.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/shutdown.o: $(ROOT)/user/shutdown.c $(SDK_INC)/tanux_power.h $(SDK_INC)/stdio.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/pg.o: $(ROOT)/user/pg.c $(SDK_INC)/gbunix.h $(SDK_INC)/unistd.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/conprobe.o: $(ROOT)/user/conprobe.c $(SDK_INC)/gbui.h $(SDK_INC)/gbunix.h $(SDK_INC)/process.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/conprobe.elf: $(SDK_LIB_OBJS) $(BUILD)/conprobe.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/conprobe.o

$(BUILD)/conprobe.bin: $(BUILD)/conprobe.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/rootfs/conprobe: $(ROOT)/tools/packgbx.py $(BUILD)/conprobe.elf $(BUILD)/conprobe.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/conprobe.elf --bin $(BUILD)/conprobe.bin --out $@

# PC self-test (owner request 2026-12-23): checks every user-visible
# feature of this build on the real machine.
$(BUILD)/hwtest.o: $(ROOT)/user/hwtest.c $(SHARED_INC)/mouse.h $(GBUI_HDRS) $(SDK_INC)/process.h $(SDK_INC)/stdlib.h $(SDK_INC)/streams.h $(SDK_INC)/string.h $(SDK_INC)/unistd.h $(SDK_INC)/tanux_display.h $(SDK_INC)/tanux_input.h $(SDK_INC)/tanux_power.h $(SDK_INC)/tanux_store.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -I$(SHARED_INC) -c $< -o $@

$(BUILD)/hwtest.elf: $(SDK_LIB_OBJS) $(BUILD)/hwtest.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/hwtest.o

$(BUILD)/hwtest.bin: $(BUILD)/hwtest.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/rootfs/hwtest: $(ROOT)/tools/packgbx.py $(BUILD)/hwtest.elf $(BUILD)/hwtest.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/hwtest.elf --bin $(BUILD)/hwtest.bin --out $@

$(BUILD)/chello.elf: $(SDK_LIB_OBJS) $(BUILD)/chello.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/chello.o

$(BUILD)/echo.elf: $(SDK_LIB_OBJS) $(BUILD)/echo.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/echo.o

$(BUILD)/cat.elf: $(SDK_LIB_OBJS) $(BUILD)/cat.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/cat.o

$(BUILD)/gsh.elf: $(SDK_LIB_OBJS) $(BUILD)/gsh.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/gsh.o

$(BUILD)/gbtop.elf: $(SDK_LIB_OBJS) $(BUILD)/gbtop.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/gbtop.o

# abi-test only: gfx.h shim (C-050 / C-051) and limit names (C-056)
# compile-and-link check. Never packed into the ramdisk.
$(BUILD)/gfxshim.o: $(ROOT)/tests/gfxshim.c $(SDK_INC)/gbunix.h $(SDK_INC)/gfx.h $(SDK_INC)/gbui.h $(SDK_INC)/ui.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/gfxshim.elf: $(SDK_LIB_OBJS) $(BUILD)/gfxshim.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/gfxshim.o

$(BUILD)/ls.elf: $(SDK_LIB_OBJS) $(BUILD)/ls.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/ls.o

$(BUILD)/pwd.elf: $(SDK_LIB_OBJS) $(BUILD)/pwd.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/pwd.o

$(BUILD)/sort.elf: $(SDK_LIB_OBJS) $(BUILD)/sort.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/sort.o

$(BUILD)/args.elf: $(SDK_LIB_OBJS) $(BUILD)/args.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/args.o

$(BUILD)/sdhello.elf: $(SDK_LIB_OBJS) $(BUILD)/sdhello.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/sdhello.o

$(BUILD)/termdemo.elf: $(SDK_LIB_OBJS) $(BUILD)/termdemo.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/termdemo.o

$(BUILD)/formattest.elf: $(SDK_LIB_OBJS) $(BUILD)/formattest.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/formattest.o

$(BUILD)/edit.elf: $(SDK_LIB_OBJS) $(BUILD)/edit.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/edit.o

$(BUILD)/copy.elf: $(SDK_LIB_OBJS) $(BUILD)/copy.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/copy.o

$(BUILD)/filecopy.elf: $(SDK_LIB_OBJS) $(BUILD)/filecopy.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/filecopy.o

$(BUILD)/sh.elf: $(SDK_LIB_OBJS) $(BUILD)/sh.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/sh.o

$(BUILD)/procdemo.elf: $(SDK_LIB_OBJS) $(BUILD)/procdemo.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/procdemo.o

$(BUILD)/proc_root.elf: $(SDK_LIB_OBJS) $(BUILD)/proc_root.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/proc_root.o

$(BUILD)/proc_peer.elf: $(SDK_LIB_OBJS) $(BUILD)/proc_peer.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/proc_peer.o

$(BUILD)/jobloop.elf: $(SDK_LIB_OBJS) $(BUILD)/jobloop.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/jobloop.o

$(BUILD)/ovfill.elf: $(SDK_LIB_OBJS) $(BUILD)/ovfill.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/ovfill.o

$(BUILD)/reboot.elf: $(SDK_LIB_OBJS) $(BUILD)/reboot.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/reboot.o

$(BUILD)/screen.elf: $(SDK_LIB_OBJS) $(BUILD)/screen.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/screen.o

$(BUILD)/input.elf: $(SDK_LIB_OBJS) $(BUILD)/inputprog.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/inputprog.o

$(BUILD)/store.elf: $(SDK_LIB_OBJS) $(BUILD)/storeprog.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/storeprog.o

$(BUILD)/shutdown.elf: $(SDK_LIB_OBJS) $(BUILD)/shutdown.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/shutdown.o

$(BUILD)/pg.elf: $(SDK_LIB_OBJS) $(BUILD)/pg.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/pg.o

$(BUILD)/schedprog.o: $(ROOT)/user/sched.c $(SDK_INC)/process.h $(SDK_INC)/stdio.h $(SDK_INC)/unistd.h | $(BUILD)
	$(CC) $(SDK_CFLAGS) -c $< -o $@

$(BUILD)/schedprog.elf: $(SDK_LIB_OBJS) $(BUILD)/schedprog.o $(ROOT)/user/user.ld
	$(LD) $(USER_LDFLAGS) -T $(ROOT)/user/user.ld -o $@ $(SDK_LIB_OBJS) $(BUILD)/schedprog.o

$(BUILD)/schedprog.bin: $(BUILD)/schedprog.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/chello.bin: $(BUILD)/chello.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/echo.bin: $(BUILD)/echo.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/cat.bin: $(BUILD)/cat.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/gsh.bin: $(BUILD)/gsh.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/gbtop.bin: $(BUILD)/gbtop.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/ls.bin: $(BUILD)/ls.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/pwd.bin: $(BUILD)/pwd.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/sort.bin: $(BUILD)/sort.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/args.bin: $(BUILD)/args.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/sdhello.bin: $(BUILD)/sdhello.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/termdemo.bin: $(BUILD)/termdemo.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/formattest.bin: $(BUILD)/formattest.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/edit.bin: $(BUILD)/edit.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/copy.bin: $(BUILD)/copy.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/filecopy.bin: $(BUILD)/filecopy.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/sh.bin: $(BUILD)/sh.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/procdemo.bin: $(BUILD)/procdemo.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/proc_root.bin: $(BUILD)/proc_root.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/proc_peer.bin: $(BUILD)/proc_peer.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/jobloop.bin: $(BUILD)/jobloop.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/ovfill.bin: $(BUILD)/ovfill.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/reboot.bin: $(BUILD)/reboot.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/screen.bin: $(BUILD)/screen.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/input.bin: $(BUILD)/input.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/store.bin: $(BUILD)/store.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/shutdown.bin: $(BUILD)/shutdown.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/pg.bin: $(BUILD)/pg.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/rootfs/sched: $(ROOT)/tools/packgbx.py $(BUILD)/schedprog.elf $(BUILD)/schedprog.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/schedprog.elf --bin $(BUILD)/schedprog.bin --out $@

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
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; m=$(KERNEL_SECTORS)*512; assert n<=m, f'kernel {n} exceeds $(KERNEL_SECTORS)-sector load window'; print(f'MEASURE: kernel.bin {n} B of {m} B ({m-n} B free)')"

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

$(BUILD)/rootfs/gbtop: $(ROOT)/tools/packgbx.py $(BUILD)/gbtop.elf $(BUILD)/gbtop.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/gbtop.elf --bin $(BUILD)/gbtop.bin --out $@

$(BUILD)/rootfs/ls: $(ROOT)/tools/packgbx.py $(BUILD)/ls.elf $(BUILD)/ls.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/ls.elf --bin $(BUILD)/ls.bin --out $@

$(BUILD)/rootfs/pwd: $(ROOT)/tools/packgbx.py $(BUILD)/pwd.elf $(BUILD)/pwd.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/pwd.elf --bin $(BUILD)/pwd.bin --out $@

$(BUILD)/rootfs/sort: $(ROOT)/tools/packgbx.py $(BUILD)/sort.elf $(BUILD)/sort.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/sort.elf --bin $(BUILD)/sort.bin --out $@

$(BUILD)/rootfs/args: $(ROOT)/tools/packgbx.py $(BUILD)/args.elf $(BUILD)/args.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/args.elf --bin $(BUILD)/args.bin --out $@

$(BUILD)/rootfs/sdhello: $(ROOT)/tools/packgbx.py $(BUILD)/sdhello.elf $(BUILD)/sdhello.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/sdhello.elf --bin $(BUILD)/sdhello.bin --out $@

$(BUILD)/rootfs/termdemo: $(ROOT)/tools/packgbx.py $(BUILD)/termdemo.elf $(BUILD)/termdemo.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/termdemo.elf --bin $(BUILD)/termdemo.bin --out $@

$(BUILD)/rootfs/formattest: $(ROOT)/tools/packgbx.py $(BUILD)/formattest.elf $(BUILD)/formattest.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/formattest.elf --bin $(BUILD)/formattest.bin --out $@

$(BUILD)/rootfs/edit: $(ROOT)/tools/packgbx.py $(BUILD)/edit.elf $(BUILD)/edit.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/edit.elf --bin $(BUILD)/edit.bin --out $@

$(BUILD)/rootfs/copy: $(ROOT)/tools/packgbx.py $(BUILD)/copy.elf $(BUILD)/copy.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/copy.elf --bin $(BUILD)/copy.bin --out $@

$(BUILD)/rootfs/filecopy: $(ROOT)/tools/packgbx.py $(BUILD)/filecopy.elf $(BUILD)/filecopy.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/filecopy.elf --bin $(BUILD)/filecopy.bin --out $@

$(BUILD)/rootfs/sh: $(ROOT)/tools/packgbx.py $(BUILD)/sh.elf $(BUILD)/sh.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/sh.elf --bin $(BUILD)/sh.bin --out $@

$(BUILD)/rootfs/procdemo: $(ROOT)/tools/packgbx.py $(BUILD)/procdemo.elf $(BUILD)/procdemo.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/procdemo.elf --bin $(BUILD)/procdemo.bin --out $@

$(BUILD)/rootfs/proc_root: $(ROOT)/tools/packgbx.py $(BUILD)/proc_root.elf $(BUILD)/proc_root.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/proc_root.elf --bin $(BUILD)/proc_root.bin --out $@

$(BUILD)/rootfs/proc_peer: $(ROOT)/tools/packgbx.py $(BUILD)/proc_peer.elf $(BUILD)/proc_peer.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/proc_peer.elf --bin $(BUILD)/proc_peer.bin --out $@

$(BUILD)/rootfs/jobloop: $(ROOT)/tools/packgbx.py $(BUILD)/jobloop.elf $(BUILD)/jobloop.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/jobloop.elf --bin $(BUILD)/jobloop.bin --out $@

$(BUILD)/rootfs/ovfill: $(ROOT)/tools/packgbx.py $(BUILD)/ovfill.elf $(BUILD)/ovfill.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/ovfill.elf --bin $(BUILD)/ovfill.bin --out $@

$(BUILD)/rootfs/reboot: $(ROOT)/tools/packgbx.py $(BUILD)/reboot.elf $(BUILD)/reboot.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/reboot.elf --bin $(BUILD)/reboot.bin --out $@

$(BUILD)/rootfs/screen: $(ROOT)/tools/packgbx.py $(BUILD)/screen.elf $(BUILD)/screen.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/screen.elf --bin $(BUILD)/screen.bin --out $@

$(BUILD)/rootfs/input: $(ROOT)/tools/packgbx.py $(BUILD)/input.elf $(BUILD)/input.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/input.elf --bin $(BUILD)/input.bin --out $@

$(BUILD)/rootfs/store: $(ROOT)/tools/packgbx.py $(BUILD)/store.elf $(BUILD)/store.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/store.elf --bin $(BUILD)/store.bin --out $@

$(BUILD)/rootfs/shutdown: $(ROOT)/tools/packgbx.py $(BUILD)/shutdown.elf $(BUILD)/shutdown.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/shutdown.elf --bin $(BUILD)/shutdown.bin --out $@

$(BUILD)/rootfs/pg: $(ROOT)/tools/packgbx.py $(BUILD)/pg.elf $(BUILD)/pg.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/pg.elf --bin $(BUILD)/pg.bin --out $@

$(BUILD)/rootfs/spawn: $(ROOT)/tools/packgbx.py $(BUILD)/spawn.elf $(BUILD)/spawn.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/spawn.elf --bin $(BUILD)/spawn.bin --out $@

$(BUILD)/rootfs/nest: $(ROOT)/tools/packgbx.py $(BUILD)/nest.elf $(BUILD)/nest.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/nest.elf --bin $(BUILD)/nest.bin --out $@

$(BUILD)/rootfs/orphan: $(ROOT)/tools/packgbx.py $(BUILD)/orphan.elf $(BUILD)/orphan.bin | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	python3 $(ROOT)/tools/packgbx.py --elf $(BUILD)/orphan.elf --bin $(BUILD)/orphan.bin --out $@

# Generic copy/compile/link/pack for portable Game Boy command-line
# sources listed in CSDK_CLI. Quoted includes resolve against the
# copied file in x86/build/apps and the x86/sdk/include shims.
define CSDK_CLI_RULES
$$(BUILD)/apps/$(1).c: $$(CSDK_CLI_SRC_$(1)) | $$(BUILD)
	mkdir -p $$(BUILD)/apps
	cp $$< $$@

$$(BUILD)/$(1).o: $$(BUILD)/apps/$(1).c $$(SDK_INC)/stdio.h $$(SDK_INC)/unistd.h $$(SDK_INC)/fcntl.h $$(SDK_INC)/stdlib.h $$(SDK_INC)/ctype.h $$(SDK_INC)/string.h | $$(BUILD)
	$$(CC) $$(CSDK_CLI_CFLAGS) -c $$< -o $$@

$$(BUILD)/$(1).elf: $$(SDK_LIB_OBJS) $$(BUILD)/$(1).o $$(ROOT)/user/user.ld
	$$(LD) $$(USER_LDFLAGS) -T $$(ROOT)/user/user.ld -o $$@ $$(SDK_LIB_OBJS) $$(BUILD)/$(1).o

$$(BUILD)/$(1).bin: $$(BUILD)/$(1).elf
	$$(OBJCOPY) -O binary $$< $$@

$$(BUILD)/rootfs/$(1): $$(ROOT)/tools/packgbx.py $$(BUILD)/$(1).elf $$(BUILD)/$(1).bin | $$(BUILD)
	mkdir -p $$(BUILD)/rootfs
	python3 $$(ROOT)/tools/packgbx.py --elf $$(BUILD)/$(1).elf --bin $$(BUILD)/$(1).bin --out $$@
endef
$(foreach cli,$(CSDK_CLI) $(CSDK_WAIT),$(eval $(call CSDK_CLI_RULES,$(cli))))

$(BUILD)/guidemo.o: $(GBUI_HDRS)
$(BUILD)/notes.o: $(GBUI_HDRS) $(SDK_INC)/process.h
$(BUILD)/notesmenu.o: $(GBUI_HDRS) $(SDK_INC)/shell_args.h
$(BUILD)/files.o $(BUILD)/fileview.o: $(GBUI_HDRS) $(SDK_INC)/shell_args.h $(SDK_INC)/process.h
$(BUILD)/fileops.o: $(GBUI_HDRS) $(SDK_INC)/shell_args.h $(SDK_INC)/streams.h
$(BUILD)/paint.o: $(SDK_INC)/gfx.h $(SDK_INC)/gbunix.h $(SDK_INC)/shell_args.h
$(BUILD)/desk.o: CSDK_CLI_CFLAGS += -I$(SHARED_INC)
$(BUILD)/desk.o: $(SDK_INC)/gfx.h $(SDK_INC)/input.h $(SDK_INC)/gbunix.h \
	$(SDK_INC)/process.h $(SHARED_INC)/mouse.h $(SHARED_INC)/desk_art.h

$(BUILD)/ramdisk.img: $(ROOT)/tools/mkramdisk.py $(ROOT)/tools/packgbx.py \
		$(ROOT)/rootfs/README.TXT $(ROOT)/rootfs/motd.txt \
		$(ROOT)/rootfs/MANUAL.TXT $(ROOT)/rootfs/input.conf \
		$(ROOT)/rootfs/screen.conf $(ROOT)/rootfs/store.conf \
		$(ROOT)/tests/fixtures/pgwrap.txt $(VERSION_FILE) $(MILESTONE_FILE) \
		$(BUILD)/rootfs/hello $(BUILD)/rootfs/fault \
		$(BUILD)/rootfs/chello $(BUILD)/rootfs/echo $(BUILD)/rootfs/cat \
		$(BUILD)/rootfs/spawn $(BUILD)/rootfs/nest $(BUILD)/rootfs/orphan \
		$(BUILD)/rootfs/gsh $(BUILD)/rootfs/gbtop $(BUILD)/rootfs/ls \
		$(BUILD)/rootfs/pwd $(BUILD)/rootfs/sort $(BUILD)/rootfs/args \
		$(BUILD)/rootfs/sdhello $(BUILD)/rootfs/termdemo \
		$(BUILD)/rootfs/formattest $(BUILD)/rootfs/edit \
		$(BUILD)/rootfs/copy $(BUILD)/rootfs/filecopy \
		$(BUILD)/rootfs/sh $(BUILD)/rootfs/ovfill \
		$(BUILD)/rootfs/reboot $(BUILD)/rootfs/shutdown \
		$(BUILD)/rootfs/pg $(BUILD)/rootfs/sched $(BUILD)/rootfs/screen \
		$(BUILD)/rootfs/input $(BUILD)/rootfs/store \
		$(BUILD)/rootfs/conprobe $(BUILD)/rootfs/hwtest \
		$(BUILD)/rootfs/procdemo $(BUILD)/rootfs/proc_root \
		$(BUILD)/rootfs/proc_peer $(BUILD)/rootfs/jobloop \
		$(CSDK_CLI_ROOTFS) | $(BUILD)
	mkdir -p $(BUILD)/rootfs
	cp $(ROOT)/rootfs/README.TXT $(ROOT)/rootfs/motd.txt \
		$(ROOT)/rootfs/MANUAL.TXT $(ROOT)/rootfs/input.conf \
		$(ROOT)/rootfs/screen.conf $(ROOT)/rootfs/store.conf $(BUILD)/rootfs/
	# /boot/version (C-027g): the two lines of the kernel shell's version.
	printf 'TanuX %s\nPC %s experimental\n' '$(TANUX_VERSION)' '$(TANUX_MILESTONE)' > $(BUILD)/rootfs/version
	# Test-only pager wrap text; ns places non-factory names at /usr/bin.
	cp $(ROOT)/tests/fixtures/pgwrap.txt $(BUILD)/rootfs/pgwrap.txt
	python3 $(ROOT)/tools/packgbx.py --fixture badhdr --out $(BUILD)/rootfs/badhdr
	python3 $(ROOT)/tools/packgbx.py --fixture sm83gbx --out $(BUILD)/rootfs/sm83gbx
	python3 $(ROOT)/tools/packgbx.py --fixture badarch --out $(BUILD)/rootfs/badarch
	python3 $(ROOT)/tools/packgbx.py --fixture toobig --out $(BUILD)/rootfs/toobig
	python3 $(ROOT)/tools/mkramdisk.py --rootfs $(BUILD)/rootfs --out $@
	@python3 -c "import pathlib; n=pathlib.Path('$@').stat().st_size; assert 0<n<=$(RAMDISK_MAX_BYTES), f'ramdisk {n} exceeds $(RAMDISK_MAX_BYTES) bytes'; assert n%512==0, 'ramdisk is not sector-aligned'"

image: check-toolchain $(QEMU_SNAPSHOT) $(BUILD)/boot.bin $(BUILD)/stage2.bin $(BUILD)/kernel.bin $(BUILD)/ramdisk.img $(BUILD)/splash.bin $(BUILD)/splash.dat
	python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); p.write_bytes(bytes(512*2880))"
	dd if=$(BUILD)/boot.bin of=$(BUILD)/gbunix.img conv=notrunc status=none
	dd if=$(BUILD)/stage2.bin of=$(BUILD)/gbunix.img seek=1 conv=notrunc status=none
	dd if=$(BUILD)/kernel.bin of=$(BUILD)/gbunix.img seek=$(KERNEL_LBA) conv=notrunc status=none
	dd if=$(BUILD)/ramdisk.img of=$(BUILD)/gbunix.img seek=$(RAMDISK_LBA) conv=notrunc status=none
	dd if=$(BUILD)/splash.bin of=$(BUILD)/gbunix.img seek=$(SPLASH_LBA) conv=notrunc status=none
	dd if=$(BUILD)/splash.dat of=$(BUILD)/gbunix.img seek=$(SPLASH_DATA_LBA) conv=notrunc status=none
	@python3 -c "import pathlib; p=pathlib.Path('$(BUILD)/gbunix.img'); b=p.read_bytes(); assert len(b)==512*2880; assert b[510]==0x55 and b[511]==0xAA; k=pathlib.Path('$(BUILD)/kernel.bin').read_bytes(); s=pathlib.Path('$(BUILD)/stage2.bin').read_bytes(); r=pathlib.Path('$(BUILD)/ramdisk.img').read_bytes(); sp=pathlib.Path('$(BUILD)/splash.bin').read_bytes(); sd=pathlib.Path('$(BUILD)/splash.dat').read_bytes(); assert b[512:512+len(s)]==s; assert b[$(KERNEL_LBA)*512:$(KERNEL_LBA)*512+len(k)]==k; assert b[$(RAMDISK_LBA)*512:$(RAMDISK_LBA)*512+len(r)]==r; assert b[$(SPLASH_LBA)*512:$(SPLASH_LBA)*512+len(sp)]==sp; assert b[$(SPLASH_DATA_LBA)*512:$(SPLASH_DATA_LBA)*512+len(sd)]==sd; assert $(KERNEL_LBA)==1+$(STAGE2_SECTORS); assert $(RAMDISK_LBA)==$(KERNEL_LBA)+$(KERNEL_SECTORS); assert $(SPLASH_DATA_LBA)==$(SPLASH_LBA)+$(SPLASH_SECTORS); assert $(STAGE2_SECTORS)<=8; assert $(KERNEL_SECTORS)<=176; assert len(s)==$(STAGE2_SECTORS)*512; assert len(sp)==$(SPLASH_SECTORS)*512; assert len(sd)==$(SPLASH_DATA_SECTORS)*512; assert $(RAMDISK_LBA)+($(RAMDISK_MAX_BYTES)//512)<=$(SPLASH_LBA)"
	@python3 -c "import hashlib,json,pathlib; b=pathlib.Path('$(BUILD)/gbunix.img').read_bytes(); pathlib.Path('$(BUILD)/IMAGE-MANIFEST.json').write_text(json.dumps({'version':'$(TANUX_VERSION)','milestone':'$(TANUX_MILESTONE)','image':'gbunix.img','bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},indent=2)+'\\n')"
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

textapps-test: image
	sh $(ROOT)/tests/textapps.sh

writefs-test: image
	sh $(ROOT)/tests/writefs.sh

power-test: image
	sh $(ROOT)/tests/power.sh

scrollback-test: image
	sh $(ROOT)/tests/scrollback.sh

pager-test: image
	sh $(ROOT)/tests/pager.sh

manual-test: image
	sh $(ROOT)/tests/manual.sh

sched-test: image
	sh $(ROOT)/tests/sched.sh

jobs-test: image
	sh $(ROOT)/tests/jobs.sh

pipes-test: image
	sh $(ROOT)/tests/pipes.sh

keys-test: image
	sh $(ROOT)/tests/keys.sh

cli-test: image
	sh $(ROOT)/tests/cli.sh

etc-test: image
	sh $(ROOT)/tests/etc.sh

display-test: image
	sh $(ROOT)/tests/display.sh

input-test: image
	sh $(ROOT)/tests/input.sh

store-test: image
	sh $(ROOT)/tests/store.sh

persist-test: image
	sh $(ROOT)/tests/persist.sh

console-test: image
	sh $(ROOT)/tests/console.sh

palette-test: image
	sh $(ROOT)/tests/palette.sh

canvas-test: image
	sh $(ROOT)/tests/canvas.sh

mouse-test: image
	sh $(ROOT)/tests/mouse.sh

gbui-test: image
	sh $(ROOT)/tests/gbui.sh

desk-test: image
	sh $(ROOT)/tests/desk.sh

files-test: image
	sh $(ROOT)/tests/desk.sh files

paint-test: image
	sh $(ROOT)/tests/paint.sh

abi-test: check-toolchain $(BUILD)/gfxshim.elf $(CSDK_WAIT_ELFS)
	sh $(ROOT)/tests/abi.sh

hwtest-test: image
	sh $(ROOT)/tests/hwtest.sh

test: files-test paint-test persist-test desk-test gbui-test mouse-test smoke memory userprobe userreturn userctx userident userfd ramdisk-test syscall-test loader-test sdkapps-test spawn-test gsh-test splash-test dirs-test textapps-test writefs-test power-test scrollback-test pager-test manual-test sched-test jobs-test pipes-test keys-test cli-test etc-test display-test input-test store-test console-test palette-test canvas-test abi-test hwtest-test

clean:
	rm -rf $(BUILD)
