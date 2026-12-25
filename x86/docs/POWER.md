# TanuX PC power control

Reboot and shutdown are core PC features. This note documents the
single kernel shutdown path, the persistence hook list, APM detection,
QEMU power-off, and the safe-to-turn-off fallback. QEMU success is not
ThinkPad validation.

## One shutdown path

`power_shutdown` in `x86/kernel/power.c` is the single kernel shutdown
path. `power_reboot` and `power_off` only choose reset or power-off
after that path returns from the hooks. The path:

1. Refuse a second entry while a shutdown is already running.
2. Show the text screen. Disable interrupts, drain the keyboard queue, and
   wait for COM1 to finish the last serial byte (`close_everything`).
3. Run the registered persistence hooks, then print
   `power: shutdown hooks done` on VGA and COM1.
4. Reset or power off.

If a hook fails, the path prints `power: shutdown stopped` instead and
returns: programs go on, and calls 50 and 51 return the error of the hook.
A graphics program gets its picture back after 5 seconds, the time to read
the reason.

Callers that share this path:

| Entry | Path |
|---|---|
| ABI v0 `sys_reboot` (50) / `sys_poweroff` (51) | Allowed for the G-Shell session process tree |
| Packed `/usr/bin/reboot` and `/usr/bin/shutdown` | G-Shell PATH lookup of those names |
| Kernel-shell `reboot` and `shutdown` | Direct kernel commands |
| Ctrl+Alt+Del | `power_poll` while the kernel waits for keys, on PIT ticks, and in overlong-line discard loops |

The Game Boy edition has no software power-off. Restart there is
`restart` in an init-launched G-Shell, or `reboot yes` in native
recovery. PC `reboot` and `shutdown` take no confirmation word. That
divergence is recorded in [PLATFORM-DIFFERENCES.md](PLATFORM-DIFFERENCES.md).

## Persistence hooks

```c
typedef int (*power_hook_fn)(void); /* 0, or a SYS_ error */
int power_hook_add(power_hook_fn fn);
```

At most four hooks. `save.c` registers the one hook there is: it writes the
RAM overlay to the boot floppy **before** reset or power-off (contract
C-036). See [OVERLAY.md](OVERLAY.md), "Saving to the floppy".

A hook prints why it failed. Hooks run with interrupts on, but they may run
inside the timer interrupt (Ctrl+Alt+Del), so they must not wait for an
interrupt or for `pit_ticks`; the floppy driver polls. A Ctrl+Alt+Del during
a shutdown or while the floppy is in use waits until that is over.

## Reboot

After the hooks:

1. Pulse the 8042 keyboard controller: wait until the input buffer is
   empty, then write `0xFE` to port `0x64`.
2. If the machine is still running, write `0x02` then `0x06` to port
   `0xCF9`.
3. If that also returns, load a null IDT and raise interrupt 3 so the
   CPU triple-faults and the chipset resets.

The boot splash runs again after a successful reset.

## Shutdown and power-off

After the same hooks:

1. If the test-only methods-disabled flag is set, skip every
   power-off method.
2. If stage2 recorded APM, copy the real-mode stub to `0x00006000`,
   drop paging and protected mode, load the real-mode IVT, restore
   the BIOS PIC vectors, disconnect any earlier APM interface,
   connect the real-mode interface, and request APM power-off
   (`INT 15h AX=5307h`, BX=1, CX=3).
3. Only when QEMU methods are enabled: write `0x2000` to the
   i440fx-PIIX4 PM1a port `0x604`, then write `0` to isa-debug-exit
   port `0xF4`. Tests attach
   `-device isa-debug-exit,iobase=0xf4,iosize=0x04`.
4. If the machine is still running, clear the screen, print
   `It's now safe to turn off your computer.` centered on VGA row 12
   (column 20) and on COM1, and halt with interrupts off.

QEMU methods are enabled only when LBA 884 byte 1 is the test-only
`0x5A`. A normal QEMU boot of `gbunix.img` therefore uses APM, then
the safe-to-turn-off halt, matching the ThinkPad path. The ThinkPad
380ED predates reliable ACPI. Power-off on that machine is expected
to use APM. QEMU `-machine pc` usually implements APM and PIIX4
`0x604`.

## Real-mode APM detection

Stage2, still in real mode after the splash:

- `INT 15h AX=5300h`, BX=0. Success with BX=`PM` records APM version
  and flags in the boot power block at `0x00005420` (magic `PWR1`).
- `INT 15h AX=5303h` records the 32-bit protected-mode interface
  (CS, entry, lengths, DS, 16-bit CS) when the BIOS provides it,
  then `AX=5304h` disconnects so the BIOS is not left connected
  while the kernel never polls APM events.

Power-off later returns to real mode because the BIOS ROM sits outside
the kernel identity map. The 32-bit interface is recorded for a later
protected-mode caller; this step uses the documented real-mode return
path.

`kernel_main` copies that boot block during `power_init`, then continues
the retained P2a diagnostics. After the VGA row-0 greeting check it
prints `power: APM present` or `power: APM absent`, plus
`power: APM 32-bit interface recorded` and `power: methods disabled`
when those flags are set. Those lines wait until after the greeting
check so the 80×25 text console still holds
`TanuX PC 32-bit i386` on row 0.

Boot power block at `0x00005420`:

| Offset | Field |
|---|---|
| 0 | magic `PWR1` (`0x31525750`) |
| 4 | flags: bit0 APM present, bit1 APM 32-bit recorded, bit2 methods disabled, bit3 QEMU methods |
| 8 | APM version at +8, APM flags at +10, 32-bit CS at +12, CS length at +14, entry at +16, DS at +20, DS length at +22, 16-bit CS at +24, reserved at +26 |

## Test-only boot flag

LBA 884 of the floppy (the first sector after the splash payload) is
unused by the normal image. Stage2 reads that sector. Byte 0 `0xA5`
sets the methods-disabled flag. Byte 1 `0x5A` enables QEMU PM1a and
isa-debug-exit. `x86/tests/power.sh` copies the image for those cases.
The normal `gbunix.img` leaves both bytes zero, so QEMU methods stay
off.

## ABI and programs

`sys_reboot` and `sys_poweroff` take no arguments. Success does not
return. A caller outside the G-Shell session tree receives `-EPERM`. A failed
save returns `-ENOSPC`, `-EROFS` or `-EIO`.
The SDK wrappers in `x86/sdk/include/tanux_power.h` return `-1` for
that failure (C-004b). Shared `c_sdk/` sources do not include that
header (C-023).

Kernel-shell `run reboot` is denied after G-Shell has exited, because
the G-Shell PID is cleared. Use the kernel-shell `reboot` command, or
type `gsh` and then `reboot`.

## Checks

`make -C x86 test` includes `x86/tests/power.sh`. That focused QEMU
test requires:

- G-Shell `shutdown` runs the hooks and QEMU exits with status 0 or 1,
  without a second splash and without the safe-to-turn-off fallback
- G-Shell `reboot` prints `power: shutdown hooks done` and shows the
  boot splash again
- Ctrl+Alt+Del via QEMU `sendkey` runs the hooks and reboots
- kernel-shell `reboot` runs the hooks and shows the splash
- kernel-shell `shutdown` runs the hooks and QEMU exits
- the safe-to-turn-off fallback when the methods-disabled flag is set
- `exit`, kernel-shell `help`, then `gsh` returns the `/home> `
  prompt; `echo relaunched` must run, not only echo as typed; a second
  `exit` reprints the kernel-shell return hint
- Up then Down restores the unfinished draft; Up then Enter reruns the
  last command; `clear` then Up still recalls that command; Ctrl+C
  leaves G-Shell running; Ctrl+D at `/home> ` prints
  `G-Shell closed.` and the kernel-shell return hint

## Limitations

- If a failed Ctrl+Alt+Del interrupts a full-screen text program such as
  `edit`, the messages stay on its screen until the program redraws.
- Ctrl+C is recorded as SIGINT, but this kernel has no signal delivery
  yet, so Ctrl+C currently has no process effect.
- Shift+PageUp / Shift+PageDown scroll the VGA console; see
  ARCHITECTURE.md.
- isa-debug-exit and PIIX4 `0x604` run only when the test-only QEMU
  methods flag is set. They are not ThinkPad power methods.
- Loaded programs enter ring 3 with IF set, so PIT ticks and keyboard
  IRQs can arrive while a program runs. Diagnostic contexts still enter
  with IF clear. `pit_on_irq` calls `power_poll` on every PIT tick, so
  Ctrl+Alt+Del is handled during kernel waits, scheduler idle `hlt`,
  and a diagnostic `sleep` outside a loaded session.
- QEMU is not ThinkPad 380ED validation. APM on that BIOS, 8042 reset,
  and the safe-to-turn-off halt remain owner hardware tests. APM
  disconnect after boot still needs owner hardware testing.
- No physical disk is written.
