# Init and the replaceable boot environment (0.6.5.6)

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

## Recovery

- Hold B at power-on to skip automatic launch for that boot. Ordinary native launch and writable files remain available. Enter gsh to launch manually.
- Hold Start + Select at power-on for factory mode: native apps and active ROM covers are blocked. After repair, patch normal permits native launch unless journal validation failed.
- Invalid config, failed load, or shell return enters ROM recovery once. Factory mode also bypasses active covers.
- The first rendered interactive input prompt acknowledges readiness and clears the existing SRAM pending marker. Noninteractive or graphical shells may call gb_init_ready(). Power cycling after readiness starts normally. Reset before acknowledgement triggers existing factory recovery.
- This is a boot-success marker, not a runtime watchdog. For a native loop after readiness try [A+B+Select+Start](SCHEDULER.md). If that fails, reset into recovery. Persistent job supervision, GBTop restart requests and automatic package rollback are future work.

## Device discovery contract

The init_probe hook currently returns zero: the dock transport/driver does not exist yet. It does not probe the physical link port or simulate a dock. Capability bits: dock ready (1), keyboard ready (2), mouse ready (4), storage ready (8), network ready (16). Initial layout selection requires both dock and keyboard readiness for external layout. All current boots choose handheld. External layout is a contract, not a working input mode. The real bounded serial handshake, hotplug, terminal switching and optional service startup follow with actual drivers in 0.8.

## Native status API

SDCC call(0), GBX ABI header 4, 81 jump-table entries:

    int gb_init_info(unsigned int field);  /* 30ED */
    int gb_init_ready(void);              /* 30F0 */

Fields 0–4: capabilities, layout (0 handheld / 1 external), reason, last shell exit (0–255, sentinel 255 until return), ready (0/1). Reason distinguishes real status 255 from the sentinel. Invalid field returns -1. Reason: 0 initial, 1 launching, 2 running, 3 manual recovery, 4 configured recovery, 5 malformed config, 6 shell unavailable/invalid, 7 shell returned, 8 safe recovery. Acknowledgement is idempotent for the active init-selected root; other callers fail. Seven audited WRAM bytes C9D8–C9DE; no GBUFS change.

## Verification

Instruction tests cover default and alternate boot, writable replacement, strict config and GBX validation, readiness, status, pre-ready reset, manual/factory recovery, task slots and layout selection. PyBoy tests drive actual joypad input and save persistence. Recovery-specific tests hold B at boot.

0.6.5.8.1: GBTop can now run inside G-Shell. Init still supervises boot/return only; runtime shell replacement and preservation of jobs across shell exit remain future work.

## 0.6.5.8.2
GBTop can run validated foreground children and terminate permitted shell background jobs. Init runtime shell replacement remains next.
