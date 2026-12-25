# Init and the replaceable boot environment (0.7.2.3)

The ROM kernel starts a separate init component after SRAM geometry detection, journal replay, recovery checks, filesystem initialization and LCD setup. Init occupies no task slot, validates a configured GBX through the existing loader and hands over to it. The root shell is PID 1 in group mode. Init resumes when the native session returns and never repeatedly restarts a failing shell.

## Configure the shell

A missing /etc/init.conf selects the effective /usr/bin/gsh, including a compatible writable shadow. The original factory record is verified before its load; shell=factory deliberately bypasses writable shadows. The file is one ASCII line:

    shell=factory

or:

    shell=recovery

or an explicit alternate:

    shell=/usr/local/bin/alt

The keywords factory and recovery or an absolute GBX path up to 37 bytes, optionally followed by LF or CRLF, is accepted. No quoting, spaces, extra lines or comments. Malformed, oversized, missing-target and invalid-image cases fall back to verified native recovery, retaining files for repair. Explicit paths still use legacy VFS lookup; a deliberately configured shell=/usr/bin/gsh may select an existing writable shadow. No config is created on blank saves.

For a local-bin alternate, use the native editor in ordinary (not factory-safe) mode or import a one-line init.conf into /etc offline. The full local path does not fit the 37-byte write command. In the editor, enter exactly:

    shell=/usr/local/bin/alt

Remove /etc/init.conf to restore the default. Install alternate executables separately in SRAM using the save tool. They must use the appropriate ABI and are trusted code. Flag-3 group leaders can launch foreground children; standalone graphical shells are also accepted by the loader.

## Restart or replace a running shell

Save your work first. Both commands end the entire group, including background jobs.

| In a shell started by init | Result |
|---|---|
| restart | Reread /etc/init.conf and launch the selected program. A missing config selects the effective /usr/bin/gsh. |
| restart /usr/bin/alt | Launch the installed program once. Leave the persistent configuration untouched. |
| exit | Return to ROM recovery without launching another program. |

The 37-byte interactive line accommodates 29 bytes after the word restart and a space. A relative path, embedded spaces or control characters fail before teardown. Once a request is accepted, the kernel closes the current group before resolving and loading the next image. A missing or damaged executable therefore launches verified native recovery once. Manual gsh still follows legacy lookup. Reboot with shell=factory to guarantee factory boot. Hold B during the next boot to repair a bad override.

In a foreground GBTop launched by the supervised shell, select PID 1 and press Select. Press Select again to cancel, or A to confirm. This asks init for a configured restart. The kill operation still rejects PID 1. A shell started manually from ROM recovery has no live init frame.

### `reboot` and `shutdown` (0.7.5 step, contract C-055b, C-026d)

Owner parity plan (AJ, 2026-12-24): the PC has `reboot` and `shutdown`, so the Game Boy has the same names as shared programs, `c_sdk/sdcc/reboot.c` and `c_sdk/sdcc/shutdown.c`. They are userspace only: there is no kernel, ABI, GBX, GBUFS or save change. They are the 68th and 69th factory programs, appended after `pg` (`kernel/rompack.py` ranks 11 and 12), so earlier factory IDs stay put; their overlay flags are spill bytes BDDA and BDDB.

- **`reboot yes`** calls `gb_power(GB_POWER_REBOOT)` and then `gb_init_switch(INIT_RESTART, 0)`, the call G-Shell's `restart` and GBTop's PID 1 restart use. Init accepts it because `reboot` is the direct foreground child of the waiting init-selected shell; it ends the whole group and relaunches the configured shell. From a script, a pipeline or a manually started shell init returns -1 and `reboot` prints `Reboot denied` (exit 1; the PC program's message and status, C-055b). Without the word `yes` it prints `Type reboot yes` (exit 2), the confirmation rule recovery's `reboot yes` already had (C-026b). The rule comes from `GB_REBOOT_CONFIRM` in `gbunix.h` (C-055d): 1 on the Game Boy; 0 on the PC, where plain `reboot` is enough and arguments are ignored. The constant adds no code: the Game Boy program is byte-identical to the one before it. `test_reboot_confirm_pyboy` also builds the source with 0. The Game Boy cannot reset its CPU from software, so this is a session restart, not a cold boot.
- **`shutdown`** calls `gb_power(GB_POWER_OFF)`, clears the screen, draws `It's now safe to` / `turn off.` on rows `ROWS/2-1` and `ROWS/2`, and waits on `gb_key` forever, ignoring every press. It draws with the full-screen subset because text that a running child writes to the console only appears when the shell redraws its ring; a message printed with `gb_puts` was measured never to show while `shutdown` held the terminal. Without the terminal (for example as a background job) `gb_key` fails, so the code then writes the message to the console and exits 0; that path is not covered by the test yet.
- **Why no kernel change.** GBUFS writes are synchronous and journaled (`unistd.h`, [durability](DURABILITY.md)), so a completed write is already in battery SRAM and there is nothing to flush; the test writes a file, runs `shutdown`, switches off at the message and reads the file back on the next boot. `gb_key` (`term_key` in `kernel/terminal.py`) yields while it waits, so the held terminal does not stop the scheduler. `gb_power` is the constant 0 in `gbunix.h` (like `gb_key_char`): no system call. A cut during a write in progress is handled by journal replay, as at any other moment; background jobs keep running behind the message.
- **Size.** `reboot` 208-byte GBX, mem_len 212 (174 code, 38 BSS: the `shell_args` copy); `shutdown` 195-byte GBX, mem_len 172 (all code).
- **Factory ID headroom: none left.** With these two, TOTAL is 245 and the `/rom` view aliases end at `VIEW_TOTAL` 254, the largest `kernel/build.py` accepts below ROOT 255 (see [GBUI](GBUI.md)). The next factory program needs a namespace change first.

Test: `tests/test_power_pyboy.py` (both profiles; profile `power` in `tools/test_profiles.py`).

## Recovery

- Hold B at power-on to skip automatic launch for that boot. Ordinary native launch and writable files remain available. Enter gsh to launch manually.
- Hold Start + Select at power-on for factory mode: ordinary native apps and active ROM covers are blocked. Verified factory recovery starts automatically unless B is held. After repair, patch normal permits native launch unless journal validation failed.
- Invalid config, failed load, requested recovery, restart limit and SAFE enter verified native recovery once. Holding B overrides this and selects the ROM monitor. A normal shell return still enters the ROM monitor. Explicit shell=recovery selects the native factory GBX; exit returns to the monitor. Factory mode also bypasses active covers.
- The first rendered interactive input prompt acknowledges readiness and clears the existing SRAM pending marker. Noninteractive or graphical shells may call gb_init_ready(). Power cycling after readiness starts normally. Reset before acknowledgement triggers existing factory recovery.
- This is a boot-success marker, not a runtime watchdog. For a native loop after readiness try [A+B+Select+Start](SCHEDULER.md). If that fails, reset into recovery. Three unattended reloads are allowed. A fourth request returns to recovery. Root console submission resets this budget. No implicit retry follows a normal or failed return. Recovery never rolls back a package.

## Device discovery contract

The init_probe hook currently returns zero: the dock transport/driver does not exist yet. It does not probe the physical link port or simulate a dock. Capability bits: dock ready (1), keyboard ready (2), mouse ready (4), storage ready (8), network ready (16). Initial layout selection requires both dock and keyboard readiness for external layout. All current boots choose handheld. External layout is a contract, not a working input mode. The real bounded serial handshake, hotplug, terminal switching and optional service startup follow with actual drivers in 0.8.

## Native status API

SDCC call(0), GBX ABI header 4, 99 jump-table entries:

    int gb_init_info(unsigned int field);  /* 30ED */
    int gb_init_ready(void);              /* 30F0 */
    int gb_init_switch(unsigned int action, const char *path); /* 30FC */

Fields 0–4: capabilities, layout (0 handheld / 1 external), reason, last shell exit (0–255, sentinel 255 until return), ready (0/1). Reason distinguishes real status 255 from the sentinel. Invalid field returns -1. Reason: 0 initial, 1 launching, 2 running, 3 manual recovery, 4 configured recovery, 5 malformed config, 6 shell unavailable/invalid, 7 shell returned, 8 safe recovery, 9 requested recovery, 10 restart limit. Acknowledgement is idempotent for the active init-selected root; other callers fail. Nine WRAM bytes occupy C9D8–C9DE and CB86–CB87. GBUFS remains at version 10.

## Verification

Instruction tests cover default and alternate boot, writable replacement, strict config and GBX validation, readiness, status, pre-ready reset, manual/factory recovery, task slots and layout selection. PyBoy tests drive actual joypad input and save persistence. Recovery-specific tests hold B at boot.

The new [ABI call](ABI.md) accepts INIT_CAN_RESTART (0), INIT_RESTART (1), INIT_REPLACE (2) and INIT_RECOVER (3). A query returns zero when authorized. Rejected requests return -1. An accepted action never returns. The ready init-selected group root must own the terminal. Its direct foreground child can query or restart only while the root is waiting for that child. A standalone shell may still acknowledge readiness and return to recovery.

See the [handoff engineering report](SHELL-HANDOFF.md) for conditions, cleanup, tests and measured costs.

## Trusted factory recovery

Type recovery at the resident ROM monitor even in SAFE/JFAULT, or configure shell=recovery for a normal boot. The private entry checks the exact factory record (currently /usr/bin/recovery) and a two-byte checksum of the compact loaded GBX before executing. It enters SAFE and disables covered terminal hooks, rejects background attachment, skips the ordinary pending marker, and clears the private CB6E flag on return or recoverable stack abort. The app offers help, ls, cd, pwd, bounded cat, df, mkdir, rmdir, touch, rename, write, bounded append, rm, restore and status. Restore the factory boot with restore yes (journaled replacement of /etc/init.conf with shell=factory). A faulted journal refuses the configuration write. Use reset erase only if deliberately discarding the entire writable volume. Use reboot yes to apply restore yes without erasing storage. Exit or B+Start returns to the monitor in SAFE; patch normal re-enables ordinary apps when integrity allows.

The legacy repair monitor retains advanced commands and is the fallback for a failed native recovery load. Further relocation is planned alongside the editable namespace: a protected GBUFS factory-only lookup of the recovery entry must ignore overlays; the read-only /rom view also exposes the original factory files, while normal system paths and init configuration remain editable and native components are replaceable. The next normal boot must honor an intentional compatible shell update; factory boot remains independent. No old-save migration is required under the alpha policy. See [consolidation](CONSOLIDATION.md).

**0.7.2.1 update:** missing init.conf now resolves the editable /usr/bin/gsh, including an installed shadow. Explicit shell=factory still verifies and loads the immutable original; shell=recovery and the trusted ROM-monitor entry bypass ordinary overlays. Recovery accepts reset erase for a confirmed full writable-layer reset. Failed shell launch now enters native recovery, with the ROM monitor as last resort.
