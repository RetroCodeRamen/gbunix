# Init and the replaceable boot environment (0.7.1)

The ROM kernel starts a separate init component after SRAM geometry detection, journal replay, recovery checks, filesystem initialization and LCD setup. Init occupies no task slot, validates a configured GBX through the existing loader and hands over to it. The root shell is PID 1 in group mode. Init resumes when the native session returns and never repeatedly restarts a failing shell.

## Configure the shell

A missing /etc/init.conf selects /usr/bin/gsh through normal VFS resolution, including writable overlays. The file is one ASCII line:

    shell=/usr/bin/gsh

or:

    shell=recovery

Any absolute GBX path up to 37 bytes, optionally followed by LF or CRLF, is accepted. No quoting, spaces, extra lines or comments. Malformed, oversized, missing-target and invalid-image cases fall back to the ROM interpreter, retaining files for repair. No config is created on blank saves.

From recovery, set a different installed shell within the command-entry limit:

    cd /etc
    write init.conf shell=/usr/bin/alt

Remove /etc/init.conf to restore the default. Install alternate executables separately in SRAM using the save tool. They must use the appropriate ABI and are trusted code. Flag-3 group leaders can launch foreground children; standalone graphical shells are also accepted by the loader.

## Restart or replace a running shell

Save your work first. Both commands end the entire group, including background jobs.

| In a shell started by init | Result |
|---|---|
| restart | Reread /etc/init.conf and launch the selected program. A missing config selects /usr/bin/gsh. |
| restart /usr/bin/alt | Launch the installed program once. Leave the persistent configuration untouched. |
| exit | Return to ROM recovery without launching another program. |

The 37-byte interactive line accommodates 29 bytes after the word restart and a space. A relative path, embedded spaces or control characters fail before teardown. Once a request is accepted, the kernel closes the current group before resolving and loading the next image. A missing or damaged executable therefore leaves you at the ROM prompt. To try the default G-Shell manually, type gsh. Hold B during the next boot to repair a bad override.

In a foreground GBTop launched by the supervised shell, select PID 1 and press Select. Press Select again to cancel, or A to confirm. This asks init for a configured restart. The kill operation still rejects PID 1. A shell started manually from ROM recovery has no live init frame.

## Recovery

- Hold B at power-on to skip automatic launch for that boot. Ordinary native launch and writable files remain available. Enter gsh to launch manually.
- Hold Start + Select at power-on for factory mode: native apps and active ROM covers are blocked. After repair, patch normal permits native launch unless journal validation failed.
- Invalid config, failed load, or shell return enters ROM recovery once. Factory mode also bypasses active covers.
- The first rendered interactive input prompt acknowledges readiness and clears the existing SRAM pending marker. Noninteractive or graphical shells may call gb_init_ready(). Power cycling after readiness starts normally. Reset before acknowledgement triggers existing factory recovery.
- This is a boot-success marker, not a runtime watchdog. For a native loop after readiness try [A+B+Select+Start](SCHEDULER.md). If that fails, reset into recovery. Three unattended reloads are allowed. A fourth request returns to recovery. Root console submission resets this budget. No implicit retry follows a normal or failed return. Recovery never rolls back a package.

## Device discovery contract

The init_probe hook currently returns zero: the dock transport/driver does not exist yet. It does not probe the physical link port or simulate a dock. Capability bits: dock ready (1), keyboard ready (2), mouse ready (4), storage ready (8), network ready (16). Initial layout selection requires both dock and keyboard readiness for external layout. All current boots choose handheld. External layout is a contract, not a working input mode. The real bounded serial handshake, hotplug, terminal switching and optional service startup follow with actual drivers in 0.8.

## Native status API

SDCC call(0), GBX ABI header 4, 93 jump-table entries:

    int gb_init_info(unsigned int field);  /* 30ED */
    int gb_init_ready(void);              /* 30F0 */
    int gb_init_switch(unsigned int action, const char *path); /* 30FC */

Fields 0–4: capabilities, layout (0 handheld / 1 external), reason, last shell exit (0–255, sentinel 255 until return), ready (0/1). Reason distinguishes real status 255 from the sentinel. Invalid field returns -1. Reason: 0 initial, 1 launching, 2 running, 3 manual recovery, 4 configured recovery, 5 malformed config, 6 shell unavailable/invalid, 7 shell returned, 8 safe recovery, 9 requested recovery, 10 restart limit. Acknowledgement is idempotent for the active init-selected root; other callers fail. Nine WRAM bytes occupy C9D8–C9DE and CB86–CB87. GBUFS remains at version 10.

## Verification

Instruction tests cover default and alternate boot, writable replacement, strict config and GBX validation, readiness, status, pre-ready reset, manual/factory recovery, task slots and layout selection. PyBoy tests drive actual joypad input and save persistence. Recovery-specific tests hold B at boot.

The new [ABI call](ABI.md) accepts INIT_CAN_RESTART (0), INIT_RESTART (1), INIT_REPLACE (2) and INIT_RECOVER (3). A query returns zero when authorized. Rejected requests return -1. An accepted action never returns. The ready init-selected group root must own the terminal. Its direct foreground child can query or restart only while the root is waiting for that child. A standalone shell may still acknowledge readiness and return to recovery.

See the [handoff engineering report](SHELL-HANDOFF.md) for conditions, cleanup, tests and measured costs.

## Planned recovery boundary

The [consolidation plan](DESIGN-DIRECTION.md) will move full recovery commands to a validated immutable factory GBX (proposed /sbin/recovery), preserving boot failure handling even when writable storage is unavailable, with a tiny resident emergency fallback if loading fails. Explicit factory paths will replace implicit boot shadows; user-selected shells may still be installed and configured by absolute path. These are future contracts, not current behavior. The future shared input-event layer precedes the actual Dock drivers.
