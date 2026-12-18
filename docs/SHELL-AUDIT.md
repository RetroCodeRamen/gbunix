# Shell resource audit: 0.6.5.4 versus 0.6.5.5

Measured against immutable release tags, with the current recovery shell as an additional control. No runtime changes made by this audit. Instructions: `PYTHONPATH=. python3 tools/benchmark_shell_instructions.py`; CGB emulation: `PYTHONPATH=. ../venv/bin/python tools/benchmark_shell_frames.py` (PyBoy required). Both tools run from the repository root, require both release tags and ROMs, and write raw JSON to /tmp. Archived measured results are under [benchmarks](benchmarks/).

## Findings

- ROM capacity remains 262144 bytes. G-Shell adds 3792 bytes of factory executable payload and a 20-byte archive entry. No SRAM allocation for the factory shell. An installed writable override requires cartridge SRAM. Console buffer remains 640 bytes.
- Idle recovery roles by bank 0..7: kernel, shell reservation, free, free, free, free, free, hook. Idle G-Shell: kernel, task, reserved, reserved, reserved, free, context, hook. Thus 20 KiB versus 4 KiB unreserved; the three reserved vacant task banks are not live allocations. The native shell and context are distinct from these reservations.
- Peak observed stack depth in the instruction-level harness: 43 B versus 85 B, against a 256-byte stack reservation. This is not an exhaustive stack bound; instruction harness does not model asynchronous hardware IRQ stack pressure.
- Command submission to next ready prompt, excluding typing. Instruction harness preloads the command and enters the matching submission handler; counts instructions, not cycles. PyBoy hooks observe submission and next input/main loop, with real Start press/release, three repetitions each. Values are inclusive LCD-frame spans (approximately 16.74 ms per frame, not precise elapsed time). No physical hardware power or latency measurements.
- File fixture sample.txt contains four short lines. Both shells read it. Directory listing and missing-command output differ, so those workloads are not byte-identical. The new recovery shell is a control; it has one extra factory archive entry.

| Command | Old instructions | G-Shell instructions | Old frames | G-Shell frames |
|---|---:|---:|---:|---:|
| pwd | 13790 | 32592 | 4 | 8 |
| echo hello world | 13925 | 34420 | 4 | 8 |
| ls /home | 19224 | 38846 | 4 | 9 |
| cat sample.txt | 16431 | 42932 | 4 | 9 |
| sdhello | 72080 | 121711 | 11 | 20 |
| sdargs alpha beta | 80291 | 129510 | 12 | 21 |
| missing | 42351 | 68189 | 8 | 13 |
| clear | 17665 | 32419 | 4 | 8 |
| ls /usr/bin | 254384 | 278750 | 39 | 45 |

G-Shell renders three times for each tested command; recovery renders once. G-Shell performs one full-screen clear and one attribute render even for commands that do not change palettes. Likely optimization: a console line-input API that does not paint an intermediate submitted line, and dirty/invalidation tracking to redraw once at next prompt. Restore display ownership and colors after fullscreen children; do not assume every child uses text-only output. Re-run benchmarks after changes.

The current allocator reserves banks 2-4 in group mode even when their task slots are vacant. Consider explicit bank ownership and allocation from free vacant banks rather than a fixed exclusive bank-5 lease, reserving context and hook banks. Allocation and launch must fail cleanly on exhaustion; never reclaim a live lease. Report free, live, reserved and leased separately in GBTop. Preserve standalone multi-bank executable and compiler workspace use through an explicit session transition or ownership redesign. Do not equate bank reservation with actual live use.

## GBTop as a system task manager

Observed in real PyBoy: typing gbtop in G-Shell returns "Cannot launch". Both programs are flag-3 group leaders; spawn_fg currently accepts only flag-0/1 single-bank images. Existing GBTop is 3988 bytes including its header, leaving only 116 bytes of single-bank file capacity. Current GBTop starts demo workers in nonattached mode and can only kill children it is authorized to terminate; PID 1 is protected. It is not a system-wide supervisor.

Design target:
1. Make GBTop attach as a normal task to a persistent scheduler with a shell running; separate demo mode from real task management. Enumerate actual process slots, with no automatic workers. Support a task-compatible monitor, not nested group creation.
2. Add explicit kernel/supervisor launch requests for exact GBX paths, arguments and foreground/background policy. Ordinary launch must never bypass image validation, bank ownership, descriptor cleanup or terminal ownership. Report failure or capacity exhaustion.
3. Init owns shell selection and restart policy outside the replaceable shell's lifetime. A confirmed Restart Shell request must reach the supervisor before the old shell is terminated. For the first implementation, a safe whole-session transition may close the monitor and its group, then launch the configured shell from a clean kernel context. Warn that this stops remaining session jobs. Preservation of unrelated jobs requires a persistent system-wide process table; do not claim that until tested.
4. Monitor operations: launch application, terminate permitted job, restart configured shell, choose alternate shell, enter immutable recovery. Monitor itself should be launchable without a working G-Shell. Root/shell termination is a distinct supervisor action, not unrestricted proc_kill(1).
5. Cooperative scheduler limitation: a program that never yields or returns cannot reliably be interrupted by GBTop. A system hotkey requires a separately designed interrupt-safe supervisor or preemption; hard hangs require reset and immutable recovery. No hardware memory isolation exists.
6. Validate missing/corrupt replacement, full process table, live workspace leases, foreground ownership, descriptor cleanup, repeated restart, alternate shell, and recovery on failure. Include actual PyBoy interaction and later hardware testing.

This design is a proposal; the audit does not implement a launcher, change the scheduler, or change the 0.6.5.5 release.

## Follow-up: 0.6.5.5.1 optimization results

Reproduce the three-way comparison with `PYTHONPATH=. python3 tools/benchmark_shell_instructions.py 0.6.5.5.1` and `PYTHONPATH=. ../venv/bin/python tools/benchmark_shell_frames.py 0.6.5.5.1`. For an untagged build at that version, append `--worktree` to use current symbols. Raw results are archived under benchmarks/shell-0.6.5.5.1-*.json.

| Command | Original ROM instructions | Initial G-Shell instructions | Optimized instructions | LCD frames old / initial / optimized |
|---|---:|---:|---:|---:|
| pwd | 13790 | 32592 | 11360 | 4 / 8 / 4 |
| echo hello world | 13925 | 34420 | 11949 | 4 / 8 / 4 |
| ls /home | 19224 | 38846 | 17143 | 4 / 9 / 5 |
| cat sample.txt | 16431 | 42932 | 19842 | 4 / 9 / 5 |
| sdhello | 72080 | 121711 | 78966 | 11 / 20 / 13 |
| sdargs alpha beta | 80291 | 129510 | 88162 | 12 / 21 / 14 |
| missing | 42351 | 68189 | 46562 | 8 / 13 / 9 |
| clear | 17665 | 32419 | 11004 | 4 / 8 / 4 |
| ls /usr/bin | 254384 | 278750 | 256803 | 39 / 45 / 41 |

All optimized commands render once rather than three times. No full-screen clear; palette restore occurs after successful foreground child launches. The shell reads a whole line via one new public syscall; the shared editor retains stream compatibility. Duplicate foreground path lookup removed with distinct missing-path result. Cat uses a small static buffer and chunk output. G-Shell GBX shrank from 3792 to 3682 bytes. Peak measured stack depth fell from 85 to 52 bytes (not exhaustive and excludes asynchronous IRQ pressure). The optimized shell matches ROM latency for pwd/echo/clear; tested native launches remain 17–18% slower. ROM capacity, save format, process bank reservations and application slot count unchanged. Physical timing, memory allocator redesign, persistent scrollback and GBTop supervision still pending. The original recovery and native shell differ in output for ls /usr/bin and missing commands, so those are not perfectly identical workloads.

## 0.6.5.7: persistent console performance

Same frame/instruction benchmark, now with session output and history. Each command still draws once. Row address arithmetic is constant-time; avoids full clear each command. LCD frame times for pwd/echo/ls-home/cat/sdhello/sdargs/missing/clear: 4/4/5/5/13/14/9/4, unchanged from optimized 0.6.5.5.1; ls /usr/bin 40–41 frames. Workloads differ because command echo and previous output are retained. Peak observed instruction-harness stack depth remains 52 bytes; physical timing not measured. Raw data: benchmarks/shell-0.6.5.7-*.json. The new G-Shell GBX is 3714 bytes. WRAM history uses 1254 bytes of already reserved context bank 6 plus 5 fixed bytes. No extra bank or SRAM allocation.

0.6.5.8.1: G-Shell GBX remains 3714 bytes. The loader accepts foreground flag-3 images; no new shell parser or fixed WRAM. Latency was not rebenchmarked.

## Maintenance 0.6.5.8.2.1

See CODE-REVIEW-0.6.5.8.2.1.md and benchmarks/maintenance-0.6.5.8.2.1-instructions.json for identical native command workloads. Launch and IPC costs fall substantially; built-ins nearly unchanged. Idle input no longer starves cooperative background tasks.
