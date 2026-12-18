# G-Shell supervision in v0.6.5.8.3

## What changed

Previously init had one native launch and one return path. G-Shell could only exit to ROM. Killing PID 1 would discard the shell while its foreground monitor still depended on it. Restart now unwinds the entire native session at a cooperative syscall boundary. Init still uses no task slot. Both G-Shell and GBTop are independently linked, single-bank GBX programs. The new binaries require the 30FC slot.

1. The kernel checks that the supervisor is live and ready, the caller owns the terminal, the native group is active and both recovery and journal-fault flags are clear. It rejects persistent ROM jobs and manual launches.
2. PID 1 may request a configuration reload, an absolute replacement path or ROM recovery. Only a direct foreground child for which PID 1 is currently waiting may also request a reload. GBTop arms this action separately from killing a process. It retains the selected generation across confirmation. The kernel checks permission again on commit.
3. The replacement path is copied from the current WRAM bank into the inactive ROM interpreter script buffer before changing the bank. Bounds and syntax errors return to the caller. The action and unattended reload count use CB86–CB87. The existing config stays in place.
4. With interrupts masked, the supervisor validates the mapping, slots, guard and original native return frame. It resets SP to that frame, closes live descriptors, then enters the existing group completion path. That path stops the timer, clears saved descriptors, mailboxes, leases, sleep state, parent and exit ownership, restores the original directory and returns through native cleanup. The new shell starts with an empty history. No old native continuation is resumed.
5. Init consumes the request once. It reloads through the normal GBX validator and loader, using the same startup marker and readiness acknowledgement as boot. The handoff is a loop on the boot frame. No repeated stack growth, nested mapper operation, IRQ dispatch or new syscall from interrupt context is needed.

## Recovery boundaries

The outgoing group has ended by the time the loader resolves the new program. A bad configuration, missing path or invalid executable goes to ROM for repair. A return without a request also goes to ROM and retains the exit status. Reset during startup before readiness selects safe recovery. Cooperative stack faults and emergency breaks invalidate the supervisor request and ready flag. The limit of three consecutive unattended launches prevents a ready-and-restart loop. A submitted root console line resets the count.

This mechanism requires cooperation. It cannot force an unresponsive program to make a syscall or guarantee recovery after arbitrary trusted native code corrupts memory. The [manual break](SCHEDULER.md) and boot recovery remain available. There is no implicit crash relaunch, preservation of jobs, or automatic replacement of files on SRAM. A writable G-Shell override takes precedence over the new factory program.

## Resource accounting

| Resource | v0.6.5.8.2.7 | v0.6.5.8.3 |
|---|---:|---:|
| Cartridge ROM / WRAM | 256 / 32 KiB | 256 / 32 KiB |
| Free fixed / mapped ROM | 1,993 / 3,008 B | 1,503 / 2,998 B |
| Total resident free | 5,001 B | 4,501 B |
| Free bank 15 | 12,856 B | 12,858 B |
| Init state | 7 B | 9 B |
| Public jump slots | 84 | 85 |
| Factory GBX payload | 108,656 B | 108,896 B |
| G-Shell / GBTop | 3,863 / 3,872 B | 3,959 / 4,016 B |
| Editor / hwtest | 3,838 / 3,931 B | 3,838 / 3,931 B |
| Slots / maximum group workspace | 4 / 16 KiB | 4 / 16 KiB |

The two extra free service bytes reflect the shorter version string. The next syscall will require moving the extension start at 3100. Only one unused byte follows the 30FC jump. Existing addresses must stay consistent with independently linked callers. The 47 other factory applications are byte-identical to the earlier images. GBUFS remains 10 and GBX remains 4.

## Measured behavior

Matched instruction harness and actual PyBoy runs on Kitsune. Frame spans include the submission frame. Command text was preloaded to exclude typing time. Five samples per regular command. Editor save samples use three runs. No claims about physical timing.

| Workload | Instructions before | Instructions after | PyBoy frames before → after |
|---|---:|---:|---:|
| Boot to first prompt | — | — | 91 → 91 |
| pwd | 8,427 | 8,466 | 4 → 4 |
| ls /home | 14,588 | 14,627 | 5 → 5 |
| ls /usr/bin | 253,439 | 253,478 | 40–41 → 40–41 |
| sdhello from G-Shell | 55,087 | 55,126 | 11 → 11 |
| GBTop first draw | 140,180 | 142,118 | 22 → 22 |
| GBTop first steady sample | 54,071 | 54,075 | 19 → 19–20 refresh interval |
| procdemo in recovery | 115,485 | 115,475 | 18 → 18 |
| Editor save, 199 bytes | 248,335 | 248,325 | 7 → 7 |
| Configured restart | — | 129,998 | — → 21 |
| One-shot /usr/bin/gsh | — | 122,979 | — → 20 |
| Missing /missing | — | 26,379 | — → 7 |

Both SRAM profiles gave identical handoff frame counts. The two successful handoffs used ten WRAM mapping writes, no snapshot copies and 33 bytes observed stack depth. A full four-slot restart took 130,005 instructions. G-Shell sdhello retained 37 bytes saved and 37 restored, procdemo 68 each, and GBTop first draw 37 saved and zero restored. The 180-frame worker count stayed seven idle and fell from eight to seven while editing. The input draft survived. GBTop first draw costs 1.38% more instructions. Most shell commands cost 39 additional instructions.

See the [raw measurements](benchmarks/) named maintenance-0.6.5.8.3 and stack-0.6.5.8.3-sdcc, [test results](TEST-RESULTS.txt) and [user instructions](INIT.md). Physical GBC validation remains a release gate before graphics.
